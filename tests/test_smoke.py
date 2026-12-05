"""실행 환경 확인용. 두 빌드의 홈 화면이 열리고 상품 카드가 보이는지만 본다."""

from playwright.sync_api import expect


def test_home_shows_product_cards(page, build_url):
    page.goto(build_url)
    # 두 빌드는 주소 방식이 달라서(/product/... 와 #/product/...) 둘 다 맞는 위치로 찾는다.
    cards = page.locator("a[href*='product/']")
    expect(cards.first).to_be_visible(timeout=15000)
    assert cards.count() > 0
