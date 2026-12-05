import sys
import re

try:
    from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout,
                                 QHBoxLayout, QLineEdit, QPushButton, QLabel)
    from PyQt6.QtCore import QThread, pyqtSignal, Qt

    ALIGN_CENTER = Qt.AlignmentFlag.AlignCenter
    NO_FOCUS = Qt.FocusPolicy.NoFocus
    EXEC = lambda app: app.exec()
except ImportError:
    from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout,
                                 QHBoxLayout, QLineEdit, QPushButton, QLabel)
    from PyQt5.QtCore import QThread, pyqtSignal, Qt

    ALIGN_CENTER = Qt.AlignCenter
    NO_FOCUS = Qt.NoFocus
    EXEC = lambda app: app.exec_()

import magiccube


def translate_formula(formula: str) -> str:
    """
    宽容解析魔方公式：
    允许任何由 UDFBLR/MES/XYZ 组成的字母串。
    小写字母自动匹配为宽层转动或中层转动（如 f -> Fw, e -> E）。
    """
    # 去除所有空格、换行等
    compact = re.sub(r"\s+", "", formula)
    if not compact:
        raise ValueError("公式不能为空")

    # 提取合法指令
    tokens = re.findall(r"[A-Za-z][wW]?['2]*", compact)

    # 如果提取出的长度和原字符串不一致，说明混杂了非字母数字的奇怪符号
    if "".join(tokens) != compact:
        for char in compact:
            if not char.isalpha() and char not in ("'", "2"):
                raise ValueError(f"包含非法字符 '{char}'，仅支持字母和 ' / 2")
        raise ValueError("公式格式不合法，请检查拼写")

    faces = set("UDFBLR")
    slices = set("MES")
    rotations = set("XYZ")

    out = []
    for t in tokens:
        match = re.match(r"([A-Za-z][wW]?)(['2]*)", t)
        if not match:
            raise ValueError(f"无法解析的指令: {t}")
        base, suffix = match.group(1), match.group(2)

        # 校验后缀合法
        if suffix not in ("", "'", "2", "2'", "'2"):
            raise ValueError(f"无效的后缀: {t}")

        letter = base[0].upper()

        if letter in faces:
            # f -> Fw, F -> F, Fw -> Fw
            if base.islower() or base[1:].lower() == 'w':
                out.append(letter + "w" + suffix)
            else:
                out.append(letter + suffix)
        elif letter in slices:
            # 宽容处理：e -> E, E -> E
            if base[1:].lower() == 'w':
                raise ValueError(f"中层转动不能带 w: {t}")
            out.append(letter + suffix)
        elif letter in rotations:
            # 宽容处理：y -> y, Y -> y
            if base[1:].lower() == 'w':
                raise ValueError(f"整体旋转不能带 w: {t}")
            out.append(letter.lower() + suffix)
        else:
            raise ValueError(f"未知的转动记号: '{t}'")

    return " ".join(out)


def compute_period(formula: str) -> int:
    moved = translate_formula(formula)
    cube = magiccube.Cube(3)
    n = 0
    while True:
        cube.rotate(moved)
        n += 1
        if cube.is_done():
            return n


class Worker(QThread):
    finished = pyqtSignal(int)
    error = pyqtSignal(str)

    def __init__(self, formula: str):
        super().__init__()
        self.formula = formula

    def run(self):
        try:
            self.finished.emit(compute_period(self.formula))
        except Exception as e:
            self.error.emit(str(e))


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("魔方公式周期计算器")
        self.resize(420, 220)
        self.worker = None

        layout = QVBoxLayout(self)

        self.input = QLineEdit("R U R' U'")
        self.input.setPlaceholderText("输入公式，如 furry rulers")
        self.input.returnPressed.connect(self.on_calc)
        layout.addWidget(self.input)

        row = QHBoxLayout()
        self.btn = QPushButton("计算周期")
        self.btn.clicked.connect(self.on_calc)
        # 关键修复：设置按钮不获取焦点，避免点击时输入框失焦并保留高亮
        self.btn.setFocusPolicy(NO_FOCUS)
        row.addWidget(self.btn)
        layout.addLayout(row)

        self.result = QLabel("—")
        self.result.setAlignment(ALIGN_CENTER)
        self.result.setStyleSheet("font-size: 34px; font-weight: bold;")
        layout.addWidget(self.result)

        self.status = QLabel("")
        self.status.setAlignment(ALIGN_CENTER)
        self.status.setStyleSheet("color: #c00;")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

    def on_calc(self):
        if self.worker and self.worker.isRunning():
            return

        formula = self.input.text().strip()
        if not formula:
            self.status.setText("请输入公式")
            return

        self.result.setText("…")
        self.status.setText("")
        self.btn.setEnabled(False)

        self.worker = Worker(formula)
        self.worker.finished.connect(self.on_done)
        self.worker.error.connect(self.on_error)
        self.worker.start()

    def on_done(self, period: int):
        self.result.setText(str(period))
        self.btn.setEnabled(True)

    def on_error(self, msg: str):
        self.result.setText("—")
        self.status.setText(msg)
        self.btn.setEnabled(True)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Window()
    w.show()
    sys.exit(EXEC(app))
