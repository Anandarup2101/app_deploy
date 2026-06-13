import axios from 'axios';

const api = axios.create({
  // Docker: empty REACT_APP_API_URL → same-origin (nginx proxies to backend)
  // Local dev: falls back to http://localhost:8000
  baseURL: process.env.REACT_APP_API_URL ?? "http://localhost:8000",
  
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export default api;