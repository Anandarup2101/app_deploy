import axios from 'axios';

const api = axios.create({
  // Development: Use local backend
  baseURL: "http://localhost:8000",
  
  // Production: Use Azure deployment
  // baseURL: "https://risk-analysis-gtczgeh0gse2f5a5.southindia-01.azurewebsites.net",
  
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export default api;