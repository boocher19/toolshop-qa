"""테스트할 두 빌드. 같은 TC를 두 빌드에서 똑같이 실행한다.

product: 상품 상세 화면 주소. 두 빌드의 주소 방식이 달라서 따로 적는다.
api: 상품 이름으로 상품 번호를 찾을 때 쓴다. 상품 번호는 사이트 데이터가
     초기화될 때마다 바뀌므로 TC에는 이름만 적는다.
"""

BUILDS = {
    "일반판": {
        "app": "https://practicesoftwaretesting.com",
        "api": "https://api.practicesoftwaretesting.com",
        "product": "/product/{id}",
    },
    "BugHunting판": {
        "app": "https://with-bugs.practicesoftwaretesting.com",
        "api": "https://api-with-bugs.practicesoftwaretesting.com",
        "product": "/#/product/{id}",
    },
}
