import logging

from backend.app.domains.compiler.domain.schemas.steps.locator import (
    ElementNode,
    LocatorStrategy,
    PhysicalTraits,
    SemanticTraits,
    TextTraits,
)


class TestLocatorSchema:
    def test_physical_traits_defaults(self):
        traits = PhysicalTraits()
        assert traits.tag_name is None
        assert traits.test_id is None
        assert traits.stable_attributes == {}

    def test_physical_traits_with_valid_attributes(self, caplog):
        with caplog.at_level(logging.WARNING):
            traits = PhysicalTraits(
                tag_name="input",
                test_id="customer-name-input",
                stable_attributes={"type": "text", "name": "full_name"},
            )
        assert traits.tag_name == "input"
        assert traits.test_id == "customer-name-input"
        assert traits.stable_attributes["type"] == "text"
        # Không có warning cho các attribute an toàn ngắn
        assert "CẢNH BÁO LOCATOR" not in caplog.text

    def test_physical_traits_dynamic_attributes_warning(self, caplog):
        # Kiểm tra pattern regex phát hiện chuỗi động >= 7 ký tự alphanumeric hoặc j_idt123
        with caplog.at_level(logging.WARNING):
            PhysicalTraits(
                stable_attributes={"id": "j_idt123", "class": "btn-dynamic-abcxyz12"}
            )
        assert "⚠️ [CẢNH BÁO LOCATOR]" in caplog.text
        assert "j_idt123" in caplog.text or "btn-dynamic-abcxyz12" in caplog.text

    def test_semantic_traits(self):
        traits = SemanticTraits(role="button", aria_label="Submit Order")
        assert traits.role == "button"
        assert traits.aria_label == "Submit Order"

    def test_text_traits(self):
        traits = TextTraits(
            exact_match="Submit order",
            must_contain=["Submit", "order"],
        )
        assert traits.exact_match == "Submit order"
        assert traits.must_contain == ["Submit", "order"]

    def test_element_node_defaults(self):
        node = ElementNode()
        assert isinstance(node.physical, PhysicalTraits)
        assert isinstance(node.semantic, SemanticTraits)
        assert isinstance(node.text, TextTraits)
        assert node.index is None

    def test_element_node_sample_page_order_input(self):
        # Node tương ứng với Customer Name input trên sample_page.html
        node = ElementNode(
            physical=PhysicalTraits(
                tag_name="input",
                stable_attributes={"type": "text", "placeholder": "Enter full name"},
            ),
            text=TextTraits(exact_match=None),
            index=0,
        )
        assert node.physical.tag_name == "input"
        assert node.physical.stable_attributes["placeholder"] == "Enter full name"
        assert node.index == 0

    def test_locator_strategy_sample_page_pizza_size(self):
        # LocatorStrategy định vị nút chọn size 'Large' trên sample_page.html
        # Main root -> Pizza size container -> Large option pill
        root_ancestor = ElementNode(
            physical=PhysicalTraits(
                tag_name="div",
                stable_attributes={"class": "main-order-root"},
            )
        )
        group_ancestor = ElementNode(
            physical=PhysicalTraits(
                tag_name="div",
                stable_attributes={"id": "pizza-size-container"},
            ),
            text=TextTraits(must_contain=["Pizza Size"]),
        )
        target_node = ElementNode(
            physical=PhysicalTraits(
                tag_name="div",
                stable_attributes={"data-group": "pizza-size", "data-val": "Large"},
            ),
            text=TextTraits(exact_match="Large"),
        )

        strategy = LocatorStrategy(
            iframe_chain=[],
            ancestry_chain=[root_ancestor, group_ancestor],
            target=target_node,
        )

        assert len(strategy.iframe_chain) == 0
        assert len(strategy.ancestry_chain) == 2
        assert (
            strategy.ancestry_chain[0].physical.stable_attributes["class"]
            == "main-order-root"
        )
        assert (
            strategy.ancestry_chain[1].physical.stable_attributes["id"]
            == "pizza-size-container"
        )
        assert strategy.target.text.exact_match == "Large"
        assert strategy.target.physical.stable_attributes["data-val"] == "Large"

    def test_locator_strategy_with_iframe_chain(self):
        iframe_node = ElementNode(
            physical=PhysicalTraits(
                tag_name="iframe",
                stable_attributes={"id": "payment-frame"},
            )
        )
        target_node = ElementNode(
            physical=PhysicalTraits(tag_name="button"),
            semantic=SemanticTraits(role="button"),
            text=TextTraits(exact_match="Pay Now"),
        )
        strategy = LocatorStrategy(
            iframe_chain=[iframe_node],
            target=target_node,
        )
        assert len(strategy.iframe_chain) == 1
        assert (
            strategy.iframe_chain[0].physical.stable_attributes["id"] == "payment-frame"
        )
        assert strategy.target.text.exact_match == "Pay Now"
