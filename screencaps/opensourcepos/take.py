"""Roteiro de gravação do OpenSourcePOS."""
import time


def run(page, cur, box):
    time.sleep(1.1)

    # 1. passar os olhos pela grade de produtos
    cur.to(520, 430, 1.0)
    time.sleep(0.6)

    # 2. lançar itens no carrinho
    for sel, pause in (("#p1", 0.75), ("#p2", 0.7), ("#p3", 0.7), ("#p9", 0.8)):
        cur.click(*box(sel), duration=0.7, settle=0.12)
        page.evaluate(f"addItem({sel[2:]})")
        time.sleep(pause)

    # 3. conferir o total
    cur.to(1380, 830, 0.9)
    time.sleep(1.4)

    # 4. finalizar a venda
    cur.click(*box("#fin"), duration=0.7, settle=0.15)
    page.evaluate("finish()")
    time.sleep(2.8)
