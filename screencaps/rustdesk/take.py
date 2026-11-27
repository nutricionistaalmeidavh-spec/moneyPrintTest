"""Roteiro de gravação do RustDesk."""
import time


def run(page, cur, box):
    time.sleep(1.2)

    # 1. mostrar o próprio ID e a senha de uso único
    cur.to(600, 430, 1.0)
    time.sleep(1.3)

    # 2. digitar o ID da máquina remota
    cur.click(*box("#inp"), duration=0.9, settle=0.2)
    page.evaluate("focusInput()")
    time.sleep(0.4)
    digits = "214 905 338"
    for i in range(1, len(digits) + 1):
        page.evaluate(f"typeId({digits[:i]!r})")
        time.sleep(0.11)
    time.sleep(0.7)

    # 3. conectar e abrir a sessão remota
    cur.click(*box("#conn"), duration=0.7, settle=0.1)
    page.evaluate("connect()")
    time.sleep(3.4)

    # 4. mexer na máquina remota
    cur.to(760, 480, 1.1)
    time.sleep(0.9)
    cur.to(900, 560, 0.8)
    time.sleep(1.8)
