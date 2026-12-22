// Firebase WEB APP config is a public project identifier, not an admin credential.
// Create a Spark project with no billing instrument; copy the Firebase console's Web config.
// Restrict the API key to Firebase APIs and deploy Firestore Security Rules BEFORE using.
export const firebaseConfig = Object.freeze({
  apiKey: "",
  authDomain: "",
  projectId: "",
  appId: ""
});
