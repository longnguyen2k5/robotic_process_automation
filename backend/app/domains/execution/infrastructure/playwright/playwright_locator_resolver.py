from backend.app.domains.compiler.domain.schemas.steps.locator import (
    ElementNode,
    LocatorStrategy,
)
from backend.app.domains.execution.application.interfaces.base_locator_resolver import (
    BaseLocatorResolver,
)
from playwright.async_api import Locator, Page


class PlaywrightLocatorResolver(BaseLocatorResolver[Locator]):
    def __init__(self, page: Page):
        self.page = page

    def resolve(self, locator_strategy: LocatorStrategy, page: Page | None = None) -> Locator:
        current_context = page or self.page

        # Xử lý iframe nếu có
        if locator_strategy.iframe_chain:
            for iframe_node in locator_strategy.iframe_chain:
                iframe_selector = self._build_css_selector(iframe_node)
                current_context = current_context.frame_locator(iframe_selector)

        locator_builder = current_context
        ancestry = locator_strategy.ancestry_chain or []

        # ============================================================
        # ANCESTRY CHAIN: Thu hẹp phạm vi dần bằng deepest viable scope
        # ============================================================
        for i, ancestor_node in enumerate(ancestry):
            base_css = self._build_css_selector(ancestor_node)

            # Xác định CSS của node TIẾP THEO (dùng làm ràng buộc :has())
            if i + 1 < len(ancestry):
                next_css = self._build_css_selector(ancestry[i + 1])
            else:
                # Node cuối cùng trong chain → next chính là target
                next_css = self._build_css_selector(locator_strategy.target)

            # Build selector "deepest viable scope"
            scope_css = self._build_deepest_scope_selector(base_css, next_css)

            # Kết hợp CSS + Role (nếu có)
            role = ancestor_node.semantic.role if ancestor_node.semantic else None
            if scope_css and role:
                css_loc = locator_builder.locator(scope_css)
                role_loc = locator_builder.get_by_role(role)
                locator_builder = css_loc.and_(role_loc)
            elif scope_css:
                locator_builder = locator_builder.locator(scope_css)
            elif role:
                locator_builder = locator_builder.get_by_role(role)
            else:
                raise ValueError(
                    f"ElementNode trống hoặc không đủ dữ liệu: {ancestor_node}"
                )

            # Áp dụng nth index nếu có
            if ancestor_node.index is not None:
                locator_builder = locator_builder.nth(ancestor_node.index)

        # ============================================================
        # TARGET: Định danh phần tử cụ thể trong phạm vi đã thu hẹp
        # ============================================================
        return self._resolve_target_locator(locator_builder, locator_strategy.target)

    # ================================================================
    # TARGET RESOLUTION: Tìm phần tử đích trong scope đã thu hẹp
    # ================================================================
    def _resolve_target_locator(self, parent, node: ElementNode) -> Locator:
        """
        Resolve target node — phần tử cuối cùng cần tìm.
        Dùng get_by_role() cho implicit ARIA role
        (VD: <input type='text'> có implicit role='textbox').
        """
        css_selector = self._build_css_selector(node)
        role = node.semantic.role if node.semantic else None

        if css_selector and role:
            css_locator = parent.locator(css_selector)
            role_locator = parent.get_by_role(role)
            locator = css_locator.and_(role_locator)
        elif css_selector:
            locator = parent.locator(css_selector)
        elif role:
            locator = parent.get_by_role(role)
        else:
            raise ValueError(f"ElementNode trống hoặc không đủ dữ liệu: {node}")

        if node.index is not None:
            locator = locator.nth(node.index)

        return locator

    # ================================================================
    # DEEPEST SCOPE SELECTOR: Tìm con sâu nhất khả thi
    # ================================================================
    def _build_deepest_scope_selector(
        self, base_css: str, next_descendant_css: str
    ) -> str:
        """
        Build CSS selector tìm phần tử SÂU NHẤT thỏa mãn base_css
        mà VẪN CHỨA con cháu thỏa mãn next_descendant_css.

        Pattern: {viable}:not(:has({viable}))

        Trong đó: viable = {base}:has({next})

        Ý nghĩa:
        - {base}:has({next}): Phần tử khớp base VÀ có con cháu khớp next
        - :not(:has({viable})): KHÔNG CÓ con cháu nào cũng đồng thời
          khớp base lẫn chứa next
        → Đây là phần tử SÂU NHẤT trong tập viable (leaf of viable set)

        Ví dụ thực tế:
        base = "div:has-text('📝 Fast Order Checkout')"
        next = "div:has-text('Customer name:')"

        → div.main-grid:     có con (x-box-wrapper) cũng viable → LOẠI
        → div.x-box-wrapper: KHÔNG CÓ con nào viable          → GIỮ ✅
        → div.x-section-title: không :has(next)                → LOẠI
        """
        if not base_css:
            return ""

        if next_descendant_css:
            viable = f"{base_css}:has({next_descendant_css})"
        else:
            # Không có ràng buộc next → tìm leaf tuyệt đối
            viable = base_css

        return f"{viable}:not(:has({viable}))"

    # ================================================================
    # CSS SELECTOR BUILDER (không bao gồm semantic.role)
    # ================================================================
    def _build_css_selector(self, node: ElementNode) -> str:
        """
        Xây CSS selector từ physical + semantic (trừ role) + text.
        semantic.role được xử lý riêng bởi get_by_role().
        """
        selector = ""

        if node.physical:
            tag = node.physical.tag_name or ""
            selector += tag

            if node.physical.test_id:
                safe_test_id = node.physical.test_id.replace("'", "\\'")
                selector += f"[data-testid='{safe_test_id}']"

            if node.physical.stable_attributes:
                for key, value in node.physical.stable_attributes.items():
                    safe_value = value.replace("'", "\\'")
                    selector += f"[{key}='{safe_value}']"

        if node.semantic:
            # Role: KHÔNG đưa vào CSS — được xử lý bởi get_by_role()
            if node.semantic.aria_label:
                safe_aria = node.semantic.aria_label.replace("'", "\\'")
                selector += f"[aria-label='{safe_aria}']"

        if node.text:
            if node.text.exact_match:
                safe_exact = node.text.exact_match.replace("'", "\\'")
                selector += f":text-is('{safe_exact}')"

            if node.text.must_contain:
                for text_part in node.text.must_contain:
                    safe_part = text_part.replace("'", "\\'")
                    selector += f":has-text('{safe_part}')"

        return selector
