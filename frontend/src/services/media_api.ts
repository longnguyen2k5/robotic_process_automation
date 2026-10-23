import { apiClient } from './api_client';

export interface UploadAssetResponse {
  status: string;
  relative_path: string;
  url: string;
  filename: string;
  size_bytes: number;
}

export const mediaApi = {
  /**
   * Upload file ảnh mẫu template matching OpenCV lên Storage Service (category="assets")
   * @param file File ảnh (PNG, JPG, WEBP)
   * @param subpath Thư mục con trong assets (mặc định: "targets/pizza")
   */
  uploadAssetImage: async (file: File, subpath: string = 'targets'): Promise<UploadAssetResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('subpath', subpath);

    const res = await apiClient.post<UploadAssetResponse>('/media/assets/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return res.data;
  },

  /**
   * Sinh đường dẫn URL preview ảnh trực tiếp từ backend Storage Service
   * @param relativePath Đường dẫn tương đối trong assets (ví dụ: "targets/pizza/btn_submit.png")
   */
  getAssetImageUrl: (relativePath: string): string => {
    if (!relativePath) return '';
    const clean = relativePath.replace(/^assets:\/\//, '').replace(/^assets\//, '');
    const baseUrl = apiClient.defaults.baseURL || 'http://localhost:8000/api/v1';
    return `${baseUrl}/media/assets/${clean}`;
  },
};
