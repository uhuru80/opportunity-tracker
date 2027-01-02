/* firebase-messaging-sw.js — Background Push Notifications for OppTracker */
importScripts("https://www.gstatic.com/firebasejs/10.12.5/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/10.12.5/firebase-messaging-compat.js");

// Replace these 6 placeholder lines with your real firebaseConfig from Firebase Console
const FIREBASE_CONFIG = {apiKey: "AIzaSyDYAVkhwQGdiyJLCGxlV_0VLAzEJq0Sdxc",
  authDomain: "opptracker-c612f.firebaseapp.com",
  projectId: "opptracker-c612f",
  storageBucket: "opptracker-c612f.firebasestorage.app",
  messagingSenderId: "729486384107",
  appId: "1:729486384107:web:34b1e66c1c810f3406d7ae",
  measurementId: "G-L3S5KKLGP8"
};

firebase.initializeApp(FIREBASE_CONFIG);
const messaging = firebase.messaging();

messaging.onBackgroundMessage(payload => {
  const title = (payload.notification && payload.notification.title) || "OppTracker Update";
  const body = (payload.notification && payload.notification.body) || "New internship or trainee adverts are ready.";
  self.registration.showNotification(title, {
    body,
    icon: "./icon-192.png",
    badge: "./icon-192.png",
    data: { url: (payload.data && payload.data.url) || "./" }
  });
});

self.addEventListener("notificationclick", event => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || "./";
  event.waitUntil(clients.openWindow(targetUrl));
});
