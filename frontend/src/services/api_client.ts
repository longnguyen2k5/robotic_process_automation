import axios from 'axios';

export const apiClient = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    let errorMsg = 'Lỗi hệ thống không xác định';
    const data = error.response?.data;
    if (data) {
      if (Array.isArray(data.detail)) {
        errorMsg = data.detail
          .map((d: any) => (typeof d === 'string' ? d : d.msg || JSON.stringify(d)))
          .join('; ');
      } else if (typeof data.detail === 'string') {
        errorMsg = data.detail;
      } else if (data.message) {
        errorMsg = data.message;
      }
    } else if (error.message) {
      errorMsg = error.message;
    }

    const customError = {
      status: error.response?.status,
      message: errorMsg,
      data: error.response?.data,
    };
    return Promise.reject(customError);
  }
);
