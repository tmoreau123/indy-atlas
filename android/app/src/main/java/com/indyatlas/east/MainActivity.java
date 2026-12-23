package com.indyatlas.east;
import android.app.Activity;
import android.os.Bundle;
import android.os.Build;
import android.content.ActivityNotFoundException;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.drawable.Icon;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.FrameLayout;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.content.Intent;
import android.net.Uri;
import android.util.Base64;
import android.widget.Toast;
import android.graphics.Bitmap;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.HashMap;
import java.util.Map;

public class MainActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String HOME = "https://"+HOST+"/assets/index.html";
    private static final String HOME_SHORTCUT_ID = "indy-atlas-home";
    private static final int IMPORT_CODE=1101, EXPORT_CODE=1102;
    private WebView browser;
    private ValueCallback<Uri[]> chooser;
    private String pendingExport;
    private boolean backPending;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        browser=new WebView(this);
        browser.getSettings().setJavaScriptEnabled(true);
        browser.getSettings().setDomStorageEnabled(true);
        browser.getSettings().setAllowFileAccess(false);
        browser.getSettings().setAllowContentAccess(true);
        browser.getSettings().setJavaScriptCanOpenWindowsAutomatically(false);
        browser.getSettings().setSupportMultipleWindows(false);
        browser.addJavascriptInterface(new JSBridge(),"AndroidBridge");
        browser.setWebViewClient(new WebViewClient(){
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest request){
                Uri uri=request.getUrl();
                if(!HOST.equals(uri.getHost()))return null;
                String path=uri.getPath();
                if(!isTrustedLocalAsset(uri)||path==null||!path.startsWith("/assets/"))
                    return blockedAsset();
                String name=path.substring("/assets/".length());
                if(name.isEmpty() || name.contains(".."))return blockedAsset();
                try{
                    // Same-origin automatic snow report sync. Android fetches the hosted public
                    // conditions.json as a WebView IO request, bypassing browser CORS without
                    // exposing any credentials or requiring users to paste URLs.
                    if("conditions.json".equals(name) && BuildConfig.REPORTS_URL.startsWith("https://")){
                        try{
                            HttpURLConnection conn=(HttpURLConnection)new URL(BuildConfig.REPORTS_URL).openConnection();
                            conn.setInstanceFollowRedirects(true);
                            conn.setConnectTimeout(8000);conn.setReadTimeout(10000);
                            conn.setRequestProperty("Accept", "application/json");
                            conn.setRequestProperty("User-Agent", "IndyAtlas/10 Android report reader");
                            try(InputStream remote=conn.getInputStream()){
                                if(conn.getResponseCode()!=200)throw new Exception("Reports HTTP "+conn.getResponseCode());
                                ByteArrayOutputStream payload=new ByteArrayOutputStream();
                                byte[] buffer=new byte[8192];
                                int n;
                                while((n=remote.read(buffer))!=-1){
                                    if(payload.size()+n>2000000)throw new java.io.IOException("Report response too large");
                                    payload.write(buffer,0,n);
                                }
                                byte[] bytes=payload.toByteArray();
                                Map<String,String> headers=new HashMap<>();
                                headers.put("Cache-Control", "no-store, max-age=0");
                                headers.put("Access-Control-Allow-Origin", "*");
                                return new WebResourceResponse("application/json","UTF-8",200,"OK",headers,new ByteArrayInputStream(bytes));
                            } finally {conn.disconnect();}
                        }catch(Exception ex){android.util.Log.w("IndyAtlas","Automatic report sync unavailable",ex);}
                    }
                    InputStream in=getAssets().open(name);
                    String mime=name.endsWith(".html")?"text/html":name.endsWith(".webmanifest")?"application/manifest+json":name.endsWith(".js")?"application/javascript":name.endsWith(".json")?"application/json":name.endsWith(".png")?"image/png":"text/plain";
                    if ("text/html".equals(mime)) {
                        // Android's JavascriptInterface is exposed to every frame.
                        // Native maps use the external browser, so no remote HTML
                        // frames are necessary. Enforce this at the document level,
                        // including srcdoc/data/blob frames and embedded objects.
                        Map<String,String> headers = new HashMap<>();
                        headers.put("Content-Security-Policy",
                            "frame-src 'none'; child-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'");
                        return new WebResourceResponse(mime,"UTF-8",200,"OK",headers,in);
                    }
                    return new WebResourceResponse(mime,"UTF-8",in);
                }catch(Exception e){return new WebResourceResponse("text/plain","UTF-8",404,"Not found",java.util.Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));}
            }
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest req){
                // Do not allow any sub-frame to navigate while a native bridge is
                // installed. The packaged dashboard is the only HTML app surface.
                if (!req.isForMainFrame()) return true;
                Uri uri=req.getUrl();
                if(isTrustedLocalAsset(uri))return false;
                if(uri.getScheme()!=null && (uri.getScheme().equals("https") || uri.getScheme().equals("http"))){
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, uri));
                    } catch (ActivityNotFoundException | SecurityException e) {
                        Toast.makeText(MainActivity.this, "No browser can open this link", Toast.LENGTH_LONG).show();
                    }
                    return true;
                }
                return true;
            }
        });
        browser.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onShowFileChooser(WebView view,ValueCallback<Uri[]> cb,FileChooserParams params){
                if(chooser!=null)chooser.onReceiveValue(null);chooser=cb;
                Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT);
                intent.setType("application/json");intent.addCategory(Intent.CATEGORY_OPENABLE);
                try{startActivityForResult(intent,IMPORT_CODE);return true;}
                catch(Exception ex){chooser=null;return false;}
            }
        });
        setContentViewInsideSystemBars();
        browser.loadUrl(HOME);
    }

    private static boolean isTrustedLocalAsset(Uri uri) {
        String path = uri.getPath();
        return "https".equals(uri.getScheme()) && HOST.equals(uri.getHost())
            && uri.getUserInfo() == null && (uri.getPort() == -1 || uri.getPort() == 443)
            && path != null && path.startsWith("/assets/") && !path.contains("..");
    }

    private static WebResourceResponse blockedAsset() {
        return new WebResourceResponse("text/plain","UTF-8",403,"Forbidden",
            java.util.Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
    }

    /** Native Android 8+ home screen shortcut; the launcher decides availability
     * and shows its own confirmation. This opens the APK, never Chrome. */
    private void requestHomeScreenShortcut() {
        if (isFinishing() || isDestroyed()) return;
        try {
            ShortcutManager manager = getSystemService(ShortcutManager.class);
            if (manager == null || !manager.isRequestPinShortcutSupported()) {
                Toast.makeText(this,
                    "This home screen launcher does not support in-app pinning. Use your launcher’s app drawer.",
                    Toast.LENGTH_LONG).show();
                return;
            }
            Intent launch = new Intent(this, MainActivity.class)
                .setAction(Intent.ACTION_MAIN)
                .addCategory(Intent.CATEGORY_LAUNCHER)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            ShortcutInfo shortcut = new ShortcutInfo.Builder(this, HOME_SHORTCUT_ID)
                .setShortLabel(getString(R.string.app_name))
                .setLongLabel(getString(R.string.app_name))
                .setIcon(Icon.createWithResource(this, R.mipmap.ic_launcher))
                .setIntent(launch)
                .build();
            // true means the launcher accepted the request, not that the shortcut
            // has actually been pinned. The user may still cancel.
            boolean requested = manager.requestPinShortcut(shortcut, null);
            Toast.makeText(this, requested
                ? "Follow the home screen confirmation, if prompted."
                : "Your launcher could not accept the shortcut request.",
                Toast.LENGTH_LONG).show();
        } catch (RuntimeException e) {
            android.util.Log.w("IndyAtlas", "Launcher pin request unavailable", e);
            Toast.makeText(this,
                "Could not request a home screen shortcut. Try again from the open app.",
                Toast.LENGTH_LONG).show();
        }
    }
    /**
     * Android 15 enforces edge-to-edge for targetSdk 35. Keep the actual WebView
     * viewport outside status/navigation bars, notches and the keyboard rather
     * than relying on the web page's CSS or hard-coded pixel padding.
     */
    private void setContentViewInsideSystemBars() {
        Window window = getWindow();
        final int barColor = Color.rgb(7, 28, 42);
        if (Build.VERSION.SDK_INT >= 30) {
            window.setDecorFitsSystemWindows(false);
            window.setStatusBarColor(Color.TRANSPARENT);
            window.setNavigationBarColor(Color.TRANSPARENT);
            window.setNavigationBarContrastEnforced(false);
            FrameLayout safeRoot = new FrameLayout(this);
            safeRoot.setBackgroundColor(barColor);
            safeRoot.addView(browser, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
            safeRoot.setOnApplyWindowInsetsListener((view, insets) -> {
                Insets bars = insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout());
                Insets ime = insets.getInsets(WindowInsets.Type.ime());
                view.setPadding(Math.max(bars.left, ime.left),
                    Math.max(bars.top, ime.top), Math.max(bars.right, ime.right),
                    Math.max(bars.bottom, ime.bottom));
                // The native container already applied every relevant inset.
                return WindowInsets.CONSUMED;
            });
            setContentView(safeRoot);
            WindowInsetsController controller = window.getInsetsController();
            if (controller != null) {
                // Dark brand-colored system bar backgrounds need light icons.
                controller.setSystemBarsAppearance(0,
                    WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                    | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
            }
            safeRoot.requestApplyInsets();
        } else {
            // On API 26–29, the default non-edge-to-edge decor already keeps
            // content outside system bars; do not apply their padding twice.
            window.setStatusBarColor(barColor);
            window.setNavigationBarColor(barColor);
            View decor = window.getDecorView();
            decor.setSystemUiVisibility(decor.getSystemUiVisibility()
                & ~(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
                  | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR));
            setContentView(browser);
        }
    }

    private class JSBridge{
        @JavascriptInterface public void requestHomeScreenShortcut(){
            runOnUiThread(MainActivity.this::requestHomeScreenShortcut);
        }
        @JavascriptInterface public void exportBackup(String data,String filename){
            runOnUiThread(()->{
                pendingExport=data;
                Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);intent.setType("application/json");
                intent.putExtra(Intent.EXTRA_TITLE, filename);
                try{startActivityForResult(intent,EXPORT_CODE);}catch(Exception e){Toast.makeText(MainActivity.this,"Could not open Save dialog",Toast.LENGTH_LONG).show();}
            });
        }
    }
    @Override protected void onActivityResult(int requestCode,int resultCode,Intent data){
        super.onActivityResult(requestCode,resultCode,data);
        if(requestCode==IMPORT_CODE){if(chooser!=null){chooser.onReceiveValue(resultCode==RESULT_OK && data!=null && data.getData()!=null ? new Uri[]{data.getData()}:null);chooser=null;}}
        if(requestCode==EXPORT_CODE){
            if(resultCode==RESULT_OK && data!=null && data.getData()!=null && pendingExport!=null){
                try(OutputStream out=getContentResolver().openOutputStream(data.getData())){out.write(pendingExport.getBytes(StandardCharsets.UTF_8));Toast.makeText(this,"Crew backup saved",Toast.LENGTH_SHORT).show();}
                catch(Exception e){Toast.makeText(this,"Backup save failed: "+e.getMessage(),Toast.LENGTH_LONG).show();}
            } pendingExport=null;
        }
    }
    @Override public void onBackPressed() {
        final WebView view = browser;
        if (isFinishing() || isDestroyed() || backPending) return;
        if (view == null) { super.onBackPressed(); return; }
        backPending = true;
        // The local app closes a detail/settings/other modal first. Older
        // bundled dashboards without indyBack() retain the normal back action.
        String script = "(function(){try{return typeof window.indyBack==='function'"
            + "&&window.indyBack()===true;}catch(e){return false;}})()";
        try {
            view.evaluateJavascript(script, result -> {
                backPending = false;
                if (browser != view || isFinishing() || isDestroyed()) return;
                if ("true".equals(result)) return;
                navigateBackOrFinish(view);
            });
        } catch (RuntimeException ignored) {
            backPending = false;
            if (browser == view && !isFinishing() && !isDestroyed()) navigateBackOrFinish(view);
        }
    }
    private void navigateBackOrFinish(WebView view) {
        if (view.canGoBack()) view.goBack();
        else super.onBackPressed();
    }
    @Override protected void onDestroy(){if(browser!=null){browser.destroy();browser=null;}super.onDestroy();}
}
