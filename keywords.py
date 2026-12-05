"""엑셀에 한국어로 적은 테스트 순서와 기대 결과를 브라우저 동작으로 바꾼다.

쓸 수 있는 문장은 테스트케이스.xlsx의 '작성 방법' 시트에 정리되어 있다.
새 문장이 필요하면 ACTIONS(순서)나 Screen.read(확인 항목)에 추가한다.
"""

import re
import time

from playwright.sync_api import Error

# 화면이 바뀌어도 사라지지 않도록 팝업(토스트) 문구를 나오는 즉시 모아 둔다.
# 일반판은 ngx-toastr, Bug Hunting판은 ngb-toast를 쓴다.
POPUP_WATCHER = """() => {
  window.__popups = [];
  const seen = new WeakSet();
  const BOX = '.ngx-toastr, ngb-toast, .toast';
  const collect = node => {
    if (node.nodeType !== 1) return;
    // 팝업이 바깥 상자에 감싸여 추가될 수 있어서 안쪽까지 찾는다.
    const boxes = node.matches(BOX) ? [node] : [...node.querySelectorAll(BOX)];
    for (const box of boxes) {
      if (seen.has(box)) continue;
      const message = box.querySelector('.toast-message, .toast-body') || box;
      const text = message.innerText.trim();
      if (text) { seen.add(box); window.__popups.push(text); }
    }
  };
  // 글자가 조금 늦게 채워질 수 있어서 바로 한 번, 잠시 뒤 한 번 더 본다.
  new MutationObserver(changes => changes.forEach(change => change.addedNodes.forEach(node => {
    collect(node);
    setTimeout(() => collect(node), 150);
  }))).observe(document, {subtree: true, childList: true});  // 페이지 내용이 생기기 전에 시작되므로 document 전체를 본다
}"""

# 검색칸 주변에 보이는 오류 안내 (Bootstrap/Angular에서 흔히 쓰는 표시 방법)
SEARCH_ERROR = """() => {
  const input = document.querySelector('[data-test=search-query]');
  if (!input) return null;
  const form = input.closest('form') || input.parentElement;
  const visible = e => e.offsetParent !== null && e.innerText.trim();
  const messages = [...form.querySelectorAll('.invalid-feedback, .text-danger, .alert, [role=alert], .error')]
    .filter(visible).map(e => e.innerText.trim());
  if (messages.length) return messages.join(' / ');
  if (input.classList.contains('is-invalid')) return '입력칸 빨간 테두리';
  if (input.validationMessage) return input.validationMessage;
  return '';
}"""


class WritingError(Exception):
    """앱의 결함이 아니라 TC를 잘못 적었을 가능성이 큰 문제."""


class NotFound(Exception):
    """화면에서 필요한 요소를 찾지 못한 문제. 결함일 수도, 화면 구조가 다른 것일 수도 있다."""


class Screen:
    def __init__(self, page, build):
        self.page = page
        self.build = build
        self.after = {}           # 순서 문장 → 그 순서 직후의 수량
        self.first_names = None   # 첫 화면의 상품 이름 목록
        page.set_default_timeout(10000)
        page.add_init_script(f"({POPUP_WATCHER})()")

    # ---------- 순서 ----------

    def open_home(self):
        self.page.goto(self.build["app"])
        self._wait_for_products()
        self.first_names = self._names()

    def open_product(self, name):
        response = self.page.request.get(f"{self.build['api']}/products/search", params={"q": name})
        if not response.ok:
            raise NotFound(f"상품 검색 API가 {response.status}를 돌려줘서 '{name}'을 찾지 못했습니다.")
        matches = [item for item in response.json().get("data", []) if item["name"] == name]
        if not matches:
            raise WritingError(f"'{name}'이라는 상품이 없습니다. 상품 이름을 화면과 똑같이 적어 주세요.")
        path = self.build["product"].format(id=matches[0]["id"])
        self.page.goto(self.build["app"] + path)
        self._find("[data-test=product-name]").wait_for()

    def fill_search(self, text):
        self._find("[data-test=search-query]").fill(text)

    def press(self, name):
        buttons = {
            "Search": "[data-test=search-submit]",
            "+": "[data-test=increase-quantity]",
            "-": "[data-test=decrease-quantity]",
            "Add to cart": "[data-test=add-to-cart]",
        }
        if name not in buttons:
            raise WritingError(f"'{name}' 버튼은 아직 지원하지 않습니다. '작성 방법' 시트를 확인해 주세요.")
        self._find(buttons[name]).click()
        self.page.wait_for_timeout(1500)

    def press_product(self, name):
        card = self.page.locator("a[href*='product/']").filter(
            has=self.page.locator("[data-test=product-name]", has_text=re.compile(rf"^\s*{re.escape(name)}\s*$"))
        )
        if not card.count():
            raise NotFound(f"목록에서 '{name}' 상품을 찾지 못했습니다.")
        card.first.click()
        self._find("[data-test=product-name]").wait_for()

    def fill_quantity(self, number):
        box = self._find("[data-test=quantity]")
        box.fill(number)
        box.blur()
        self.page.wait_for_timeout(500)

    ACTIONS = [
        (r"(.+) 상세 화면 열기", "open_product"),
        (r"검색칸에 (.+) 입력", "fill_search"),
        (r"수량 칸에 (\d+) 입력", "fill_quantity"),
        (r"(.+) 상품 누르기", "press_product"),
        (r"(.+) 누르기", "press"),
    ]

    def perform(self, line):
        for pattern, method in self.ACTIONS:
            match = re.fullmatch(pattern, line)
            if match:
                getattr(self, method)(*match.groups())
                self.after[line] = self._quantity()
                return
        raise WritingError(f"'{line}'은 이해할 수 없는 순서입니다. '작성 방법' 시트를 확인해 주세요.")

    # ---------- 확인 ----------

    def check(self, line):
        """(항목, 기대값, 실제값)을 돌려준다. 화면이 늦게 바뀔 수 있어 3초까지 기다린다."""
        name, separator, expected = line.partition(" = ")
        if not separator:
            raise WritingError(f"'{line}'은 '항목 = 값' 형식으로 적어 주세요.")
        deadline = time.monotonic() + 3
        while True:
            actual = self.read(name.strip(), expected.strip())
            if actual == expected.strip() or time.monotonic() > deadline:
                return name.strip(), expected.strip(), actual
            self.page.wait_for_timeout(200)

    def read(self, name, expected):
        after = re.fullmatch(r"(.+) 누른 뒤 (.+)", name)
        if after:
            step = f"{after.group(1)} 누르기"
            if step not in self.after:
                raise WritingError(f"'{name}'을 확인하려면 순서에 '{step}'가 있어야 합니다.")
            return self.after[step] if after.group(2) == "수량" else self._unknown(name)
        if name == "수량":
            return self._quantity()
        if name == "검색 문구":
            caption = self.page.locator("[data-test=search-caption]")
            return caption.inner_text().strip() if caption.count() else "없음"
        if name == "보이는 상품명 모두":
            return self._all_names_contain(expected)
        if name == "상품 목록":
            return "바뀌지 않음" if self._names() == self.first_names else "바뀜"
        if name == "오류 안내":
            return "있음" if self.page.evaluate(SEARCH_ERROR) else "없음"
        if name == "상세 화면 상품명":
            return self._find("[data-test=product-name]").inner_text().strip()
        if name in ("팝업 문구", "안내 문구"):
            popups = self.page.evaluate("window.__popups || []")
            return popups[-1] if popups else "없음"
        return self._unknown(name)

    # ---------- 도우미 ----------

    def _unknown(self, name):
        raise WritingError(f"'{name}'은 아직 지원하지 않는 확인 항목입니다. '작성 방법' 시트를 확인해 주세요.")

    def _find(self, selector):
        element = self.page.locator(selector).first
        try:
            element.wait_for(timeout=10000)
        except Error:
            raise NotFound(f"화면에서 '{selector}' 요소를 찾지 못했습니다.")
        return element

    def _wait_for_products(self):
        try:
            self.page.locator("[data-test=product-name]").first.wait_for(timeout=15000)
        except Error:
            raise NotFound("홈 화면에 상품 목록이 나타나지 않았습니다.")

    def _names(self):
        return [text.strip() for text in self.page.locator("[data-test=product-name]").all_inner_texts()]

    def _quantity(self):
        box = self.page.locator("[data-test=quantity]")
        return box.first.input_value() if box.count() else None

    def _all_names_contain(self, expected):
        match = re.fullmatch(r"(.+) 포함", expected)
        if not match:
            raise WritingError("'보이는 상품명 모두'의 기대값은 '(글자) 포함' 형식으로 적어 주세요.")
        word = match.group(1).lower()
        self.page.wait_for_timeout(500)
        names = self._names()
        if not names:
            return "상품 없음"
        missing = [name for name in names if word not in name.lower()]
        return f"{match.group(1)} 포함" if not missing else "포함 안 된 상품 있음: " + ", ".join(missing)
