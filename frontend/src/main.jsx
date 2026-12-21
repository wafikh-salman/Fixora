import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';
import { CustomerAuthProvider } from './auth/CustomerAuthContext.jsx';
import { ThemeProvider } from './theme/ThemeContext.jsx';
import { ToastProvider } from './toast/ToastContext.jsx';
import './styles/index.css';
import './styles/tokens.css';
import './styles/global.css';
import './styles/homepage.css';

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <CustomerAuthProvider>
      <ThemeProvider>
        <ToastProvider><App /></ToastProvider>
      </ThemeProvider>
    </CustomerAuthProvider>
  </React.StrictMode>,
);
