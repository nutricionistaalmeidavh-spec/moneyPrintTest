"""Roteiro de gravação do Traccar."""
import time


def run(page, cur, box):
    time.sleep(1.2)

    # 1. olhar o mapa com a frota em movimento
    cur.to(620, 420, 1.1)
    time.sleep(1.2)

    # 2. abrir o veículo na lista
    cur.click(*box("#v1"), duration=0.9, settle=0.5)

    # 3. o caminhão parte e cruza a cerca -> alerta
    page.evaluate("startTruck()")
    cur.to(900, 470, 1.0)
    time.sleep(5.6)

    # 4. conferir o evento que entrou no painel
    cur.to(1430, 760, 0.9)
    time.sleep(2.6)
    cur.to(1430, 700, 0.6)
    time.sleep(2.0)
