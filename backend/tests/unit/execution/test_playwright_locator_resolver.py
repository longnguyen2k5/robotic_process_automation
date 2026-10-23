from unittest.mock import MagicMock

import pytest
from backend.app.domains.compiler.domain.schemas.steps.locator import (
    ElementNode,
    LocatorStrategy,
    PhysicalTraits,
    SemanticTraits,
    TextTraits,
)
from backend.app.domains.execution.infrastructure.playwright.playwright_locator_resolver import (
    PlaywrightLocatorResolver,
)


class TestPlaywrightLocatorResolver:
    @pytest.fixture
    def mock_page(self):
        page = MagicMock()
        mock_locator = MagicMock()
        page.locator.return_value = mock_locator
        page.frame_locator.return_value = mock_locator
        page.get_by_role.return_value = mock_locator
        mock_locator.locator.return_value = mock_locator
        mock_locator.frame_locator.return_value = mock_locator
        mock_locator.get_by_role.return_value = mock_locator
        mock_locator.and_.return_value = mock_locator
        mock_locator.nth.return_value = mock_locator
        return page

    @pytest.fixture
    def resolver(self, mock_page):
        return PlaywrightLocatorResolver(mock_page)

    def test_build_css_selector_physical_only(self, resolver):
        node = ElementNode(
            physical=PhysicalTraits(
                tag_name="button",
                test_id="submit-order-btn",
                stable_attributes={"class": "btn-submit-action", "type": "submit"},
            )
        )
        selector = resolver._build_css_selector(node)
        assert selector.startswith("button")
        assert "[data-testid='submit-order-btn']" in selector
        assert "[class='btn-submit-action']" in selector
        assert "[type='submit']" in selector

    def test_build_css_selector_semantic_and_text(self, resolver):
        node = ElementNode(
            physical=PhysicalTraits(tag_name="div"),
            semantic=SemanticTraits(role="button", aria_label="Submit"),
            text=TextTraits(
                exact_match="Submit order", must_contain=["Submit", "order"]
            ),
        )
        selector = resolver._build_css_selector(node)
        assert selector.startswith("div")
        # semantic.role is handled via get_by_role(), not css selector
        assert "[aria-label='Submit']" in selector
        assert ":text-is('Submit order')" in selector
        assert ":has-text('Submit')" in selector
        assert ":has-text('order')" in selector

    def test_build_css_selector_escape_quotes(self, resolver):
        node = ElementNode(
            physical=PhysicalTraits(
                tag_name="button",
                test_id="user's-button",
                stable_attributes={"title": "Luigi's Special"},
            ),
            text=TextTraits(exact_match="Don't click"),
        )
        selector = resolver._build_css_selector(node)
        assert "[data-testid='user\\'s-button']" in selector
        assert "[title='Luigi\\'s Special']" in selector
        assert ":text-is('Don\\'t click')" in selector

    def test_build_deepest_scope_selector(self, resolver):
        scope = resolver._build_deepest_scope_selector("div.card", "span.price")
        assert scope == "div.card:has(span.price):not(:has(div.card:has(span.price)))"

        leaf = resolver._build_deepest_scope_selector("div.card", "")
        assert leaf == "div.card:not(:has(div.card))"

    def test_resolve_empty_target_raises_value_error(self, resolver):
        empty_node = ElementNode()
        strategy = LocatorStrategy(target=empty_node)
        with pytest.raises(ValueError) as exc:
            resolver.resolve(strategy)
        assert "ElementNode trống hoặc không đủ dữ liệu" in str(exc.value)

    def test_resolve_simple_target(self, resolver, mock_page):
        target_node = ElementNode(
            physical=PhysicalTraits(
                tag_name="button", stable_attributes={"id": "btn-pay"}
            )
        )
        strategy = LocatorStrategy(target=target_node)

        result = resolver.resolve(strategy)
        mock_page.locator.assert_called_once_with("button[id='btn-pay']")
        assert result is not None

    def test_resolve_target_with_role_and_index(self, resolver, mock_page):
        target_node = ElementNode(
            physical=PhysicalTraits(tag_name="button"),
            semantic=SemanticTraits(role="button"),
            index=2,
        )
        strategy = LocatorStrategy(target=target_node)

        result = resolver.resolve(strategy)
        mock_page.locator.assert_called_with("button")
        mock_page.get_by_role.assert_called_with("button")
        assert result is not None

    def test_resolve_with_ancestry_chain(self, resolver, mock_page):
        # Ancestor 1 -> Ancestor 2 -> Con: target
        ancestor1 = ElementNode(
            physical=PhysicalTraits(
                tag_name="div", stable_attributes={"class": "main-order-root"}
            )
        )
        ancestor2 = ElementNode(
            physical=PhysicalTraits(
                tag_name="div", stable_attributes={"id": "pizza-size-container"}
            )
        )
        target = ElementNode(
            physical=PhysicalTraits(
                tag_name="div", stable_attributes={"data-val": "Large"}
            ),
            text=TextTraits(exact_match="Large"),
        )
        strategy = LocatorStrategy(
            ancestry_chain=[ancestor1, ancestor2],
            target=target,
        )

        resolver.resolve(strategy)

        # Kiểm tra Deepest Viable Scope selector được tạo ra cho ancestor
        expected_ancestor1_scope = (
            "div[class='main-order-root']:has(div[id='pizza-size-container']):not(:has("
            "div[class='main-order-root']:has(div[id='pizza-size-container'])))"
        )
        mock_page.locator.assert_any_call(expected_ancestor1_scope)

    def test_resolve_with_iframe_chain(self, resolver, mock_page):
        iframe_node = ElementNode(
            physical=PhysicalTraits(
                tag_name="iframe", stable_attributes={"id": "payment-frame"}
            )
        )
        target = ElementNode(
            physical=PhysicalTraits(tag_name="button"),
            text=TextTraits(exact_match="Confirm"),
        )
        strategy = LocatorStrategy(
            iframe_chain=[iframe_node],
            target=target,
        )

        resolver.resolve(strategy)
        mock_page.frame_locator.assert_called_once_with("iframe[id='payment-frame']")
