
const { initializeApp } = require('firebase/app');
try {
  const app = initializeApp({});
  console.log('App init:', !!app);
} catch (e) {
  console.log('Error:', e.message);
}
