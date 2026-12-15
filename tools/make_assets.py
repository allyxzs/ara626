#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460): a estação de embarque
com as malas reais da demo. Uma mala desliza pela plataforma no GIF."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from migracao import core
from PIL import Image, ImageDraw, ImageFont

W, H = 820, 460
CORES = {"contatos": (122, 46, 46), "agenda": (46, 93, 122),
         "favoritos": (176, 122, 30), "notas": (74, 107, 46),
         "senhas": (107, 46, 93)}


def fonte(tamanho, negrito=False):
    nome = "DejaVuSerif-Bold.ttf" if negrito else "DejaVuSerif.ttf"
    caminho = "/usr/share/fonts/truetype/dejavu/" + nome
    if os.path.exists(caminho):
        return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


def cena(d, deslize=0, destaque=0):
    im = Image.new("RGB", (W, H), (43, 58, 74))
    dr = ImageDraw.Draw(im)
    # quadro de partidas
    dr.rounded_rectangle([60, 18, W - 60, 118], 8, fill=(23, 34, 45),
                         outline=(13, 20, 28), width=5)
    dr.text((W // 2, 46), "ESTAÇÃO DE EMBARQUE · ARA 626",
            font=fonte(23, True), fill=(242, 212, 146), anchor="mm")
    dr.text((W // 2, 76), "Migração de Contas — Google → Proton",
            font=fonte(16), fill=(205, 187, 141), anchor="mm")
    dr.text((W // 2, 100),
            f"{d['total']} itens · {d['unicos']} únicos · "
            f"{d['duplicados']} duplicado · {d['conflitos']} em conflito",
            font=fonte(13), fill=(255, 233, 173), anchor="mm")
    # plataforma e trilho
    dr.rectangle([0, 330, W, H], fill=(87, 69, 46))
    dr.rectangle([0, 330, W, 344], fill=(140, 143, 148))
    for x in range(0, W, 52):
        dr.rectangle([x, 344, x + 26, 356], fill=(58, 44, 28))
    # malas etiquetadas (dados reais da demo)
    malas = d["malas"]
    for i, m in enumerate(malas):
        x = 42 + i * 152 + (deslize if i == destaque else 0)
        altura = 118 + m["itens"] * 12
        y = 330 - altura
        cor = CORES.get(m["categoria"], (85, 85, 85))
        dr.rounded_rectangle([x + 38, y - 18, x + 94, y + 4], 10,
                             outline=(40, 30, 18), width=5)
        dr.rounded_rectangle([x, y, x + 132, 330], 12, fill=cor,
                             outline=(30, 22, 14), width=3)
        dr.rectangle([x + 58, y, x + 74, 330], fill=(0, 0, 0))
        dr.rectangle([x + 12, y + 16, x + 120, y + 62], fill=(247, 239, 218))
        dr.text((x + 66, y + 32), m["categoria"], font=fonte(15, True),
                fill=(67, 51, 29), anchor="mm")
        dr.text((x + 66, y + 52), ", ".join(m["formatos"]), font=fonte(11),
                fill=(107, 84, 58), anchor="mm")
        dr.text((x + 66, y + 92), str(m["itens"]), font=fonte(30, True),
                fill=(255, 248, 234), anchor="mm")
        dr.text((x + 66, 312), m["status"].upper(), font=fonte(11, True),
                fill=(255, 233, 173), anchor="mm")
    dr.text((W // 2, 392), "Troque de serviço levando seus dados, mala a mala.",
            font=fonte(19, True), fill=(247, 239, 218), anchor="mm")
    dr.text((W // 2, 422),
            "inventário · duplicados · plano de mudança · senhas mascaradas",
            font=fonte(14), fill=(232, 217, 184), anchor="mm")
    return im


def main():
    d = core.demo()
    raiz = os.path.join(os.path.dirname(__file__), "..", "assets")
    os.makedirs(raiz, exist_ok=True)
    cena(d).save(os.path.join(raiz, "print.png"))
    quadros = [cena(d, deslize=int(26 * abs(i - 6) / 6) - 13,
                    destaque=i % len(d["malas"])) for i in range(12)]
    quadros[0].save(os.path.join(raiz, "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=140, loop=0)
    print("assets gerados: print.png e demo.gif (12 quadros)")


if __name__ == "__main__":
    main()
