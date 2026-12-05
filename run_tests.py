"""엑셀의 TC를 두 빌드(일반판, Bug Hunting판)에서 실행하고 결과표와 버그 리포트 초안을 만든다.

결과 폴더 구조:
  results\\(날짜_시간)\\테스트결과.xlsx, 결과.md
  results\\(날짜_시간)\\(빌드)\\(TC 번호)\\00_홈 화면 열기.png, 01_(순서).png, ..., 확인 시점.png
  단계별 캡처는 실패하거나 확인이 필요한 TC만 남는다.

실행: .venv\\Scripts\\python.exe run_tests.py   (결과표를 열지 않으려면 --no-open)
"""

import os
import platform
import re
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from playwright.sync_api import Error, sync_playwright

from builds import BUILDS
from keywords import NotFound, Screen, WritingError

ROOT = Path(__file__).parent
CASE_FILE = ROOT / "테스트케이스.xlsx"
COLORS = {"통과": "C6EFCE", "실패": "FFC7CE", "확인 필요": "FFEB9C", "미실행": "E7E6E6"}
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(Path.home() / ".playwright-browsers"))


@dataclass
class Result:
    status: str = "미실행"
    note: str = ""
    failures: list = field(default_factory=list)
    shots: list = field(default_factory=list)   # 결과 폴더 기준 단계별 캡처 경로


@dataclass
class Case:
    id: str
    basis: str
    title: str
    steps: list
    expected: list
    manual: bool
    remark: str
    results: dict = field(default_factory=dict)


def split_lines(cell):
    """한 칸에 여러 줄로 적은 내용을 나누고 '1.' 같은 번호를 뗀다."""
    lines = [line.strip() for line in str(cell or "").splitlines()]
    return [re.sub(r"^\d+[.)]\s+", "", line) for line in lines if line]


def load_cases():
    sheet = load_workbook(CASE_FILE, data_only=True)["TC"]
    return [
        Case(str(row[0]), row[1] or "", " ".join(str(row[2] or "").split()), split_lines(row[3]),
             split_lines(row[4]), (row[5] or "").strip() == "수동", row[6] or "")
        for row in sheet.iter_rows(min_row=2, max_col=7, values_only=True)
        if row[0]
    ]


def run_case(browser, build_name, case, folder):
    result = Result()
    case.results[build_name] = result
    if case.manual:
        result.note = "수동 TC입니다. 직접 확인해 주세요."
        return
    if not case.steps or not case.expected:
        result.status, result.note = "확인 필요", "테스트 순서나 기대 결과가 비어 있습니다."
        return

    context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
    page = context.new_page()
    screen = Screen(page, BUILDS[build_name])
    # 결과 폴더\빌드\TC번호\ 에 단계마다 캡처한다. 통과하면 폴더를 지운다.
    shot_folder = folder / build_name / case.id
    shot_folder.mkdir(parents=True, exist_ok=True)

    def capture(label):
        name = f"{len(result.shots):02d}_{safe_name(label)}.png"
        try:
            page.screenshot(path=shot_folder / name)
            result.shots.append(f"{build_name}/{case.id}/{name}")
        except Error:
            pass

    try:
        screen.open_home()
        capture("홈 화면 열기")
        for step in case.steps:
            screen.perform(step)
            capture(step)
        checks = [screen.check(line) for line in case.expected]
        capture("확인 시점")
        result.failures = [check for check in checks if check[1] != check[2]]
        if result.failures:
            result.status = "실패"
            result.note = "; ".join(f"{name}: 기대 '{expected}' / 실제 '{actual}'" for name, expected, actual in result.failures)
        else:
            result.status = "통과"
    except WritingError as error:
        result.status, result.note = "확인 필요", f"TC 작성 확인: {error}"
    except (NotFound, Error) as error:
        result.status = "확인 필요"
        result.note = f"화면 확인: {str(error).splitlines()[0]} (결함일 수도, 화면 구조 차이일 수도 있습니다)"

    if result.status == "확인 필요":
        capture("멈춘 시점")
    context.close()
    if result.status == "통과":
        shutil.rmtree(shot_folder, ignore_errors=True)
        result.shots = []
        if not any(shot_folder.parent.iterdir()):
            shot_folder.parent.rmdir()


def safe_name(text):
    """파일 이름에 쓸 수 없는 글자를 바꾸고 너무 길면 자른다."""
    return re.sub(r'[\\/:*?"<>|]', "_", text).strip()[:60]


def compare(case):
    statuses = [case.results[name].status for name in BUILDS]
    return "같음" if len(set(statuses)) == 1 else "다름"


def summarize(cases, build_name):
    counts = {status: sum(case.results[build_name].status == status for case in cases) for status in COLORS}
    return f"{build_name}: " + ", ".join(f"{status} {count}" for status, count in counts.items() if count)


def bug_drafts(cases):
    """실패한 TC마다 버그 리포트 초안을 만든다. 심각도와 최종 판단은 테스터가 한다."""
    drafts = []
    for case in cases:
        for build_name, result in case.results.items():
            if result.status != "실패":
                continue
            related = ", ".join(sorted(set(re.findall(r"R-\d+", case.remark)))) or "없음"
            drafts.append({
                "제목": f"[{build_name}] {case.title}",
                "TC": case.id,
                "기준": case.basis,
                "관련 검토 질문": related,
                "빌드": f"{build_name} ({BUILDS[build_name]['app']})",
                "재현 방법": ["홈 화면을 연다"] + case.steps,
                "기대 결과": [f"{name} = {expected}" for name, expected, _ in result.failures],
                "실제 결과": [f"{name} = {actual}" for name, _, actual in result.failures],
                "캡처 폴더": f"{build_name}/{case.id}" if result.shots else "",
                "캡처": result.shots,
                "심각도": "직접 판단해 주세요",
                "비고": case.remark,
            })
    return drafts


def numbered(lines):
    return "\n".join(f"{number}. {line}" for number, line in enumerate(lines, 1))


def save_markdown(cases, drafts, environment, path):
    names = list(BUILDS)
    text = ["# 테스트 결과\n", "\n".join(f"- {summarize(cases, name)}" for name in names), f"\n{environment}\n",
            f"| TC | 기준 | 확인 내용 | {' | '.join(names)} | 비교 |", "|---|---|---|" + "---|" * len(names) + "---|"]
    for case in cases:
        cells = " | ".join(case.results[name].status for name in names)
        text.append(f"| {case.id} | {case.basis} | {case.title} | {cells} | {compare(case)} |")
    text.append("\n## 상세\n")
    for case in cases:
        for name in names:
            result = case.results[name]
            if result.status != "통과":
                text.append(f"- **{case.id} / {name} / {result.status}:** {result.note}")
    text.append("\n# 버그 리포트 초안\n" if drafts else "\n# 버그 리포트 초안\n\n실패한 TC 없음")
    for draft in drafts:
        text.append(
            f"## {draft['제목']}\n\n"
            f"- **TC:** {draft['TC']} / **기준:** {draft['기준']} / **관련 검토 질문:** {draft['관련 검토 질문']}\n"
            f"- **빌드:** {draft['빌드']}\n- **심각도:** {draft['심각도']}\n\n"
            f"**재현 방법**\n\n{numbered(draft['재현 방법'])}\n\n"
            f"**기대 결과:** {', '.join(draft['기대 결과'])}\n\n**실제 결과:** {', '.join(draft['실제 결과'])}\n\n"
            + (f"**단계별 캡처** ({draft['캡처 폴더']})\n\n" + "\n".join(
                f"{number}. [{Path(shot).stem}]({shot.replace(' ', '%20')})" for number, shot in enumerate(draft["캡처"], 1)
            ) + "\n" if draft["캡처"] else "")
        )
    path.write_text("\n".join(text) + "\n", encoding="utf-8")


def add_table(sheet, headers, rows, widths):
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    for cells in sheet.iter_rows():
        for cell in cells:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell, width in zip(sheet[1], widths):
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0B5C7A")
        sheet.column_dimensions[cell.column_letter].width = width
    sheet.freeze_panes = "A2"


def save_excel(cases, drafts, environment, path):
    names = list(BUILDS)
    book = Workbook()
    sheet = book.active
    sheet.title = "테스트 결과"
    headers = ["TC 번호", "기준 ID", "확인 내용"] + names + ["비교"] + [f"{name} 상세" for name in names] + ["TC 비고"]
    rows = [
        [case.id, case.basis, case.title] + [case.results[name].status for name in names] + [compare(case)]
        + [case.results[name].note for name in names] + [case.remark]
        for case in cases
    ]
    add_table(sheet, headers, rows, [12, 12, 40] + [12] * len(names) + [8] + [45] * len(names) + [40])
    for column, name in enumerate(names, start=4):
        for row, case in enumerate(cases, start=2):
            cell = sheet.cell(row, column)
            cell.fill = PatternFill("solid", fgColor=COLORS[cell.value])
            if case.results[name].shots:
                # 결과 칸을 누르면 그 TC의 단계별 캡처 폴더가 열린다.
                cell.hyperlink = f"{name}\\{case.id}"
                cell.font = Font(underline="single", color="0563C1")
    sheet.auto_filter.ref = sheet.dimensions
    sheet.append([])
    for name in names:
        sheet.append([summarize(cases, name)])
    sheet.append([environment])

    sheet = book.create_sheet("버그 리포트 초안")
    keys = ["제목", "TC", "기준", "관련 검토 질문", "빌드", "재현 방법", "기대 결과", "실제 결과", "캡처 폴더", "심각도", "비고"]
    rows = [[numbered(d[key]) if key == "재현 방법" else "\n".join(d[key]) if isinstance(d[key], list) else d[key]
             for key in keys] for d in drafts]
    add_table(sheet, keys, rows, (36, 12, 12, 12, 30, 40, 36, 36, 26, 16, 40))
    for row in sheet.iter_rows(min_row=2):
        link = row[8]
        if link.value:
            # 누르면 그 TC의 캡처 폴더가 열린다.
            link.hyperlink = link.value.replace("/", "\\")
            link.style = "Hyperlink"
    book.save(path)


def main():
    cases = load_cases()
    now = datetime.now()
    folder = ROOT / "results" / f"{now:%Y%m%d_%H%M%S}"
    folder.mkdir(parents=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        environment = f"{now:%Y-%m-%d %H:%M}, {platform.system()} {platform.release()}, Chromium {browser.version}"
        for build_name in BUILDS:
            print(f"\n[{build_name}] {BUILDS[build_name]['app']}")
            for case in cases:
                run_case(browser, build_name, case, folder)
                print(f"  {case.id:<11} {case.results[build_name].status:<6} {case.title}")
        browser.close()

    drafts = bug_drafts(cases)
    save_markdown(cases, drafts, environment, folder / "결과.md")
    save_excel(cases, drafts, environment, folder / "테스트결과.xlsx")
    print()
    for name in BUILDS:
        print(summarize(cases, name))
    print(f"두 빌드 결과가 다른 TC: {sum(compare(case) == '다름' for case in cases)}개")
    print(f"버그 리포트 초안: {len(drafts)}건\n저장 위치: {folder}")

    if "--no-open" not in sys.argv:
        try:
            os.startfile(folder / "테스트결과.xlsx")
        except (AttributeError, OSError):
            print("결과표를 자동으로 열지 못했습니다. 저장 위치에서 직접 열어 주세요.")


if __name__ == "__main__":
    main()
