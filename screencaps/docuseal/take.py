"""Roteiro de gravação do DocuSeal."""
import time


def run(page, cur, box):
    time.sleep(1.1)

    # 1. olhar a lista de documentos
    cur.to(760, 520, 1.0)
    time.sleep(0.5)
    cur.to(640, 690, 0.7)
    time.sleep(0.8)

    # 2. abrir um documento novo
    cur.click(*box("#newdoc"), duration=0.9, settle=0.3)
    page.evaluate("showEditor()")
    time.sleep(1.3)

    # 3. arrastar o campo de assinatura para o documento
    fx, fy = box("#fsig")
    cur.to(fx, fy, 0.8)
    time.sleep(0.35)
    page.mouse.down()
    page.evaluate("startDrag()")
    time.sleep(0.25)
    dx, dy = box("#drop")
    cur.to(dx + 120, dy - 60, 0.6)
    cur.to(dx, dy, 0.75)
    time.sleep(0.5)
    page.evaluate("endDrag()")
    page.mouse.up()
    time.sleep(1.5)

    # 4. voltar e ver o status virar assinado
    page.evaluate("showList()")
    time.sleep(0.9)
    cur.to(1050, 430, 0.8)
    time.sleep(0.6)
    page.evaluate("markSigned('st2')")
    time.sleep(0.9)
    page.evaluate("markSigned('st4')")
    time.sleep(1.6)
