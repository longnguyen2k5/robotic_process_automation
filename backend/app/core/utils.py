class DotDict(dict):
    """
    Wrapper giúp truy cập Dictionary bằng dấu chấm (dot notation).
    Hỗ trợ đệ quy an toàn cho cả simpleeval (__getitem__) và truy cập code thường (__getattr__).
    """

    def __getattr__(self, item):
        try:
            return self.__getitem__(item)
        except KeyError:
            raise AttributeError(f"Ngữ cảnh (Context) không chứa biến: '{item}'")

    def __getitem__(self, item):
        # Lấy giá trị gốc ra
        val = super().__getitem__(item)

        # Đệ quy: Nếu là dict, tự động bọc lại
        if isinstance(val, dict):
            return DotDict(val)

        # Đệ quy: Nếu là list, bọc tất cả các dict bên trong
        if isinstance(val, list):
            return [DotDict(x) if isinstance(x, dict) else x for x in val]

        return val

    def __setattr__(self, key, value):
        self[key] = value

    def __delattr__(self, item):
        try:
            del self[item]
        except KeyError:
            raise AttributeError(f"Ngữ cảnh không chứa biến: '{item}'")
