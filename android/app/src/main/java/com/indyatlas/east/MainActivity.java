package com.indyatlas.east;
import android.app.Activity;
import android.os.Bundle;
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
    private static final int IMPORT_CODE=1101, EXPORT_CODE=1102;
    private WebView browser;
    private ValueCallback<Uri[]> chooser;
    private String pendingExport;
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
                if(path==null||!path.startsWith("/assets/"))return null;
                String name=path.substring("/assets/".length());
                if(name.isEmpty() || name.contains(".."))return null;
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
                            conn.setRequestProperty("User-Agent", "IndyAtlas/9 Android report reader");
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
                    return new WebResourceResponse(mime,"UTF-8",in);
                }catch(Exception e){return new WebResourceResponse("text/plain","UTF-8",404,"Not found",java.util.Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));}
            }
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest req){
                Uri uri=req.getUrl();if(HOST.equals(uri.getHost()))return false;
                if(uri.getScheme()!=null && (uri.getScheme().equals("https") || uri.getScheme().equals("http")) && req.isForMainFrame()){
                    startActivity(new Intent(Intent.ACTION_VIEW,uri));return true;
                }
                return false;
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
        setContentView(browser);
        browser.loadUrl(HOME);
    }
    private class JSBridge{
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
    @Override public void onBackPressed(){if(browser!=null&&browser.canGoBack())browser.goBack();else super.onBackPressed();}
    @Override protected void onDestroy(){if(browser!=null){browser.destroy();browser=null;}super.onDestroy();}
}
