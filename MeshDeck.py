# -*- coding: utf-8 -*-
"""
MeshDeck - versão 1.9 (antigo Visualizador STL)
Abre modelos 3D (.stl, .3mf, .obj, .ply), mostra numa mesa de impressora e deixa
mover, girar e redimensionar a peça arrastando os controles na própria peça.

Feito em Python com PySide6 (janela) + PyOpenGL (desenho 3D) + numpy (contas).
"""
import sys
import os
import math
import re
import struct
import ctypes
import zipfile
import json
import traceback
import xml.etree.ElementTree as ET

import numpy as np

import idiomas
from idiomas import T

# ===========================================================================
#  PARTE 1 - NÚCLEO (ler, salvar e transformar modelos). Não depende da
#  janela, então dá pra reaproveitar em outros programas (ex.: miniaturas).
# ===========================================================================

FORMATOS = (".stl", ".3mf", ".obj", ".ply")
STL_DTYPE = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])


def carregar_modelo(caminho):
    """Lê .stl, .3mf, .obj ou .ply e devolve um array (N, 3, 3) de triângulos."""
    return carregar_modelo_partes(caminho)[0]


def carregar_modelo_partes(caminho):
    """Como carregar_modelo, mas também devolve as partes que o próprio arquivo nomeia (3MF):
    (triângulos, nomes, rótulo de cada triângulo) — nomes e rótulos são None quando o arquivo não tem."""
    ext = os.path.splitext(caminho)[1].lower()
    grupos = []
    if ext == EXT_MESA:
        pecas = ler_mesa(caminho)
        return np.ascontiguousarray(np.concatenate([m.atual for m in pecas])), None, None
    if ext == ".3mf":
        tris = _ler_3mf(caminho, grupos)
    elif ext == ".obj":
        tris = _ler_obj(caminho)
    elif ext == ".ply":
        tris = _ler_ply(caminho)
    else:
        tris = _ler_stl(caminho)
    if tris is None or len(tris) == 0:
        raise ValueError(T("Nenhum triângulo encontrado neste arquivo."))
    tris = np.asarray(tris, dtype=np.float32).reshape(-1, 3, 3)
    rotulos = nomes = None
    if len(grupos) > 1 and sum(n for _, n in grupos) == len(tris):
        nomes = [nome for nome, _ in grupos]
        rotulos = np.repeat(np.arange(len(grupos), dtype=np.int32), [n for _, n in grupos])
    validos = np.isfinite(tris).all(axis=(1, 2))
    tris = tris[validos]
    if rotulos is not None:
        rotulos = rotulos[validos]
    if len(tris) == 0:
        raise ValueError(T("O arquivo não tem triângulos válidos."))
    return np.ascontiguousarray(tris), nomes, rotulos


def _juntar(vertices, faces):
    """Transforma lista de pontos + faces (índices) em triângulos, ignorando índices ruins."""
    v = np.asarray(vertices, dtype=np.float64).reshape(-1, 3)
    f = np.asarray(faces, dtype=np.int64).reshape(-1, 3)
    if len(v) == 0 or len(f) == 0:
        return None
    ok = ((f >= 0) & (f < len(v))).all(axis=1)
    return v[f[ok]]


# ---- STL ----
def _ler_stl(caminho):
    with open(caminho, "rb") as f:
        dados = f.read()
    if len(dados) < 15:
        raise ValueError(T("O arquivo está vazio ou corrompido."))
    # binário: 80 bytes de cabeçalho + 4 bytes com a quantidade + 50 bytes por triângulo
    if len(dados) >= 84:
        n = struct.unpack_from("<I", dados, 80)[0]
        if n > 0 and 84 + 50 * n == len(dados):
            return _stl_binario(dados, n)
    # texto (começa com "solid")
    if dados[:512].lstrip().lower().startswith(b"solid"):
        tris = _stl_ascii(dados)
        if tris is not None and len(tris):
            return tris
    # binário com alguns bytes a mais/a menos no fim
    if len(dados) >= 134:
        n_cab = struct.unpack_from("<I", dados, 80)[0]
        n_tam = (len(dados) - 84) // 50
        if n_cab > 0 and abs(n_cab - n_tam) <= max(2, n_tam * 0.02):
            return _stl_binario(dados, min(n_cab, n_tam))
    raise ValueError(T("Não foi possível ler este arquivo como STL."))


def _stl_binario(dados, n):
    return np.frombuffer(dados, dtype=STL_DTYPE, count=n, offset=84)["v"].astype(np.float32)


def _stl_ascii(dados):
    texto = dados.decode("latin-1", errors="ignore")
    nums = re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", texto, flags=re.IGNORECASE)
    if not nums:
        return None
    try:
        v = np.array(nums, dtype=np.float64)
    except ValueError:
        return None
    qtd = (len(v) // 3) * 3
    return v[:qtd].reshape(-1, 3, 3)


# ---- 3MF (Orca, Bambu, Prusa, Cura...) ----
def _nome_local(tag):
    return tag.rsplit("}", 1)[-1]


def _atributo(el, nome):
    for k, v in el.attrib.items():
        if _nome_local(k) == nome:
            return v
    return None


def _matriz_3mf(texto):
    m = np.identity(4)
    if texto:
        try:
            n = [float(x) for x in texto.split()]
        except ValueError:
            return m
        if len(n) == 12:
            m[:3, :3] = np.array(n[:9]).reshape(3, 3)
            m[3, :3] = n[9:12]
    return m


_RE_MALHA = re.compile(rb"<((?:[A-Za-z_][\w.\-]*:)?mesh)(?:\s[^>]*)?>(.*?)</\1\s*>", re.S)
_RE_VERTICE = re.compile(rb"<(?:[\w.\-]+:)?vertex\s+x=[\"']([^\"']+)[\"']\s+y=[\"']([^\"']+)[\"']\s+z=[\"']([^\"']+)[\"']")
_RE_TRIANGULO = re.compile(rb"<(?:[\w.\-]+:)?triangle\s+v1=[\"'](\d+)[\"']\s+v2=[\"'](\d+)[\"']\s+v3=[\"'](\d+)[\"']")
_RE_TAG_V = re.compile(rb"<(?:[\w.\-]+:)?vertex\s")
_RE_TAG_T = re.compile(rb"<(?:[\w.\-]+:)?triangle\s")


def _numeros(pares, tipo):
    """Lista de grupos de bytes ((x, y, z), ...) -> array (N, 3), sem laço em Python."""
    return np.fromstring(b" ".join(b" ".join(p) for p in pares), dtype=tipo, sep=" ").reshape(-1, 3)


_SO_DECIMAIS = bytes(c if chr(c) in "0123456789.+-eE" else 32 for c in range(256))
_SO_DIGITOS = bytes(c if 48 <= c <= 57 else 32 for c in range(256))


def _malha_direta(bloco):
    """O caso mais comum (sem pinturas nem materiais): troca o que não é número por espaço e lê de uma vez."""
    fim = bloco.find(b"</vertices>")
    if fim < 0 or any(x in bloco for x in (b"pid", b"p1=", b"paint", b"slic3r", b"face_property")):
        return None
    pv, pt = bloco[:fim], bloco[fim:]
    nv, nt = pv.count(b"<vertex "), pt.count(b"<triangle ")
    ini_v, ini_t = pv.find(b"<vertex "), pt.find(b"<triangle ")
    if ini_v < 0 or ini_t < 0 or not (_RE_VERTICE.match(pv, ini_v) and _RE_TRIANGULO.match(pt, ini_t)):
        return None
    v = np.fromstring(pv[ini_v:].replace(b"vertex", b"").translate(_SO_DECIMAIS), dtype=np.float64, sep=" ")
    pt = pt[ini_t:pt.rfind(b"<triangle ") + 200]
    for x in (b"v1=", b"v2=", b"v3="):
        pt = pt.replace(x, b"")
    t = np.fromstring(pt.translate(_SO_DIGITOS), dtype=np.int64, sep=" ")
    if len(v) != 3 * nv or len(t) != 3 * nt:
        return None
    return v.reshape(-1, 3), t.reshape(-1, 3)


def _malha_rapida(bloco):
    """Pontos e faces de um <mesh> do 3MF; None se estiver escrito de um jeito diferente do comum."""
    try:
        direta = _malha_direta(bloco)
        if direta is not None:
            return direta
        vs, ts = _RE_VERTICE.findall(bloco), _RE_TRIANGULO.findall(bloco)
        if len(vs) != len(_RE_TAG_V.findall(bloco)) or len(ts) != len(_RE_TAG_T.findall(bloco)):
            return None
        v, t = _numeros(vs, np.float64), _numeros(ts, np.int64)
        return (v, t) if len(v) == len(vs) and len(t) == len(ts) else None
    except ValueError:
        return None


def _separar_malhas(xml):
    """Tira as malhas do XML (a parte pesada) para ler à parte: (xml leve, malhas)."""
    malhas = []

    def tirar(m):
        malha = _malha_rapida(m.group(2))
        if malha is None:
            return m.group(0)
        malhas.append(malha)
        return b'<' + m.group(1) + b' meshdeck="%d"/>' % (len(malhas) - 1)
    return _RE_MALHA.sub(tirar, xml), malhas


def _ler_3mf(caminho, grupos=None):
    try:
        z = zipfile.ZipFile(caminho)
    except zipfile.BadZipFile:
        raise ValueError(T("Este 3MF está corrompido (não é um arquivo compactado válido)."))
    with z:
        nomes = {n.lstrip("/").lower(): n for n in z.namelist()}
        cache = {}

        def documento(path):
            chave = path.lstrip("/").lower()
            if chave in cache:
                return cache[chave]
            if chave not in nomes:
                raise ValueError(T("O 3MF aponta para uma parte que não existe: {p}", p=path))
            leve, malhas = _separar_malhas(z.read(nomes[chave]))
            raiz = ET.fromstring(leve)
            objetos = {}
            for o in raiz.iter():
                if _nome_local(o.tag) != "object":
                    continue
                malha, comps = None, []
                for filho in o:
                    tipo = _nome_local(filho.tag)
                    if tipo == "mesh" and filho.get("meshdeck") is not None:
                        malha = malhas[int(filho.get("meshdeck"))]
                    elif tipo == "mesh":
                        vs, ts = [], []
                        for g in filho:
                            if _nome_local(g.tag) == "vertices":
                                vs = [(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in g]
                            elif _nome_local(g.tag) == "triangles":
                                ts = [(int(t.get("v1")), int(t.get("v2")), int(t.get("v3"))) for t in g]
                        malha = (vs, ts)
                    elif tipo == "components":
                        for c in filho:
                            comps.append((c.get("objectid"), _matriz_3mf(c.get("transform")), _atributo(c, "path")))
                objetos[o.get("id")] = (malha, comps, (o.get("name") or "").strip())
            itens = [(it.get("objectid"), _matriz_3mf(it.get("transform")), _atributo(it, "path"))
                     for it in raiz.iter() if _nome_local(it.tag) == "item"]
            cache[chave] = (objetos, itens)
            return cache[chave]

        principal = "3D/3dmodel.model"
        if "_rels/.rels" in nomes:
            try:
                for r in ET.fromstring(z.read(nomes["_rels/.rels"])):
                    if r.get("Type", "").endswith("/3dmodel"):
                        principal = r.get("Target")
                        break
            except ET.ParseError:
                pass

        partes = []

        def coletar(path, oid, matriz, nivel=0):
            if nivel > 20:
                return
            objetos, _ = documento(path)
            if oid not in objetos:
                return
            malha, comps, _ = objetos[oid]
            if malha is not None:
                t = _juntar(malha[0], malha[1])
                if t is not None and len(t):
                    pts = np.c_[t.reshape(-1, 3), np.ones(len(t) * 3)] @ matriz
                    partes.append(pts[:, :3].reshape(-1, 3, 3))
            for cid, mc, cpath in comps:
                coletar(cpath or path, cid, mc @ matriz, nivel + 1)

        objetos, itens = documento(principal)
        lista = itens if itens else [(oid, np.identity(4), None) for oid in objetos]
        for oid, m, ipath in lista:
            antes = sum(len(p) for p in partes)
            coletar(ipath or principal, oid, m)
            n = sum(len(p) for p in partes) - antes
            if grupos is not None and n:
                obj = documento(ipath or principal)[0].get(oid)
                nome = obj[2] if obj else ""
                grupos.append((nome or T("Parte {n}", n=len(grupos) + 1), n))

    if not partes:
        raise ValueError(T("Nenhuma peça encontrada dentro deste 3MF."))
    return np.concatenate(partes)


# ---- OBJ ----
def _ler_obj(caminho):
    vs, faces = [], []
    with open(caminho, "r", encoding="latin-1") as f:
        for linha in f:
            p = linha.split()
            if not p:
                continue
            if p[0] == "v" and len(p) >= 4:
                vs.append((float(p[1]), float(p[2]), float(p[3])))
            elif p[0] == "f" and len(p) >= 4:
                idx = []
                for tok in p[1:]:
                    i = int(tok.split("/")[0])
                    idx.append(i - 1 if i > 0 else len(vs) + i)
                for k in range(1, len(idx) - 1):
                    faces.append((idx[0], idx[k], idx[k + 1]))
    return _juntar(vs, faces)


# ---- PLY ----
PLY_TIPOS = {"char": "i1", "int8": "i1", "uchar": "u1", "uint8": "u1", "short": "i2", "int16": "i2",
             "ushort": "u2", "uint16": "u2", "int": "i4", "int32": "i4", "uint": "u4", "uint32": "u4",
             "float": "f4", "float32": "f4", "double": "f8", "float64": "f8"}


def _ler_ply(caminho):
    with open(caminho, "rb") as f:
        dados = f.read()
    fim = dados.find(b"end_header")
    if not dados.startswith(b"ply") or fim < 0:
        raise ValueError(T("Não foi possível ler este arquivo como PLY."))
    formato, elementos = None, []
    for linha in dados[:fim].decode("latin-1").splitlines():
        p = linha.split()
        if not p:
            continue
        if p[0] == "format":
            formato = p[1]
        elif p[0] == "element":
            elementos.append((p[1], int(p[2]), []))
        elif p[0] == "property" and elementos:
            if p[1] == "list":
                elementos[-1][2].append(("list", p[2], p[3], p[4]))
            else:
                elementos[-1][2].append(("val", p[1], p[2]))
    pos = dados.find(b"\n", fim) + 1
    vertices, faces = None, []

    if formato == "ascii":
        linhas = dados[pos:].decode("latin-1").split("\n")
        i = 0
        for nome, qtd, props in elementos:
            bloco = linhas[i:i + qtd]
            i += qtd
            if nome == "vertex":
                nomes = [pp[2] for pp in props if pp[0] == "val"]
                ix = [nomes.index(c) for c in "xyz"]
                vertices = [[float(l.split()[k]) for k in ix] for l in bloco]
            elif nome == "face":
                for l in bloco:
                    n = l.split()
                    if not n:
                        continue
                    c = int(n[0])
                    idx = [int(x) for x in n[1:1 + c]]
                    for k in range(1, c - 1):
                        faces.append((idx[0], idx[k], idx[k + 1]))
    elif formato in ("binary_little_endian", "binary_big_endian"):
        fim_b = "<" if formato == "binary_little_endian" else ">"
        for nome, qtd, props in elementos:
            if all(pp[0] == "val" for pp in props):
                dt = np.dtype([(pp[2], fim_b + PLY_TIPOS[pp[1]]) for pp in props])
                arr = np.frombuffer(dados, dt, count=qtd, offset=pos)
                pos += dt.itemsize * qtd
                if nome == "vertex":
                    vertices = np.stack([arr["x"], arr["y"], arr["z"]], axis=1)
                continue
            # caminho rápido: faces só com a lista de índices e todas triângulos
            if nome == "face" and len(props) == 1:
                _, tc, ti, _ = props[0]
                dt = np.dtype([("n", fim_b + PLY_TIPOS[tc]), ("i", fim_b + PLY_TIPOS[ti], (3,))])
                if pos + dt.itemsize * qtd <= len(dados):
                    arr = np.frombuffer(dados, dt, count=qtd, offset=pos)
                    if (arr["n"] == 3).all():
                        faces = arr["i"].astype(np.int64)
                        pos += dt.itemsize * qtd
                        continue
            # caminho lento: lê face por face
            for _ in range(qtd):
                indices = None
                for pp in props:
                    if pp[0] == "list":
                        _, tc, ti, pnome = pp
                        dtc = np.dtype(fim_b + PLY_TIPOS[tc])
                        c = int(np.frombuffer(dados, dtc, 1, pos)[0])
                        pos += dtc.itemsize
                        dti = np.dtype(fim_b + PLY_TIPOS[ti])
                        vals = np.frombuffer(dados, dti, c, pos)
                        pos += dti.itemsize * c
                        if pnome in ("vertex_indices", "vertex_index"):
                            indices = vals
                    else:
                        pos += np.dtype(PLY_TIPOS[pp[1]]).itemsize
                if nome == "face" and indices is not None:
                    for k in range(1, len(indices) - 1):
                        faces.append((indices[0], indices[k], indices[k + 1]))
    else:
        raise ValueError(T("Formato de PLY desconhecido."))

    if vertices is None or len(faces) == 0:
        raise ValueError(T("Este PLY não tem faces (parece ser só uma nuvem de pontos)."))
    return _juntar(vertices, faces)


# ---- salvar e contas ----
def calcular_normais(tris):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    tam = np.linalg.norm(n, axis=1, keepdims=True)
    return (n / np.maximum(tam, 1e-12)).astype(np.float32)


SUAVIZAR_ATE = 400_000   # acima disso os triângulos já são pequenos: não precisa suavizar


def normais_suaves(tris, normais, angulo=32.0):
    """
    Normal de cada canto (N*3, 3): superfícies curvas ficam lisas e as quinas continuam marcadas.
    Só junta triângulos vizinhos com menos de `angulo` graus entre eles.
    """
    n = len(tris)
    planas = np.repeat(normais, 3, axis=0)
    if n == 0 or n > SUAVIZAR_ATE:
        return planas
    v = tris.reshape(-1, 3)
    passo = max(float((v.max(0) - v.min(0)).max()) * 2e-6, 1e-7)      # pontos quase iguais são o mesmo ponto
    b = np.round((v - v.min(0)) / passo).astype(np.uint64)
    with np.errstate(over="ignore"):   # mistura X, Y e Z num número só: ordena bem mais rápido
        chave = (b[:, 0] * np.uint64(0x9E3779B97F4A7C15)) ^ (b[:, 1] * np.uint64(0xC2B2AE3D27D4EB4F))
        chave = (chave ^ (chave >> np.uint64(29))) * np.uint64(0x165667B19E3779F9) + b[:, 2] * np.uint64(0xD6E8FEB86659FD93)
    ordem = np.argsort(chave, kind="stable")
    ch = chave[ordem]
    grupo = np.cumsum(np.r_[False, ch[1:] != ch[:-1]])
    inv = np.empty(len(ordem), dtype=np.int64)
    inv[ordem] = grupo
    qtd = np.bincount(grupo)
    if float((qtd.astype(np.float64) ** 2).sum()) > 12_000_000:
        return planas
    inicio = np.r_[0, np.cumsum(qtd)[:-1]]
    e1, e2 = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    peso = np.linalg.norm(np.cross(e1, e2), axis=1).astype(np.float32)
    # todos os pares de cantos que dividem o mesmo ponto
    q = qtd[inv[ordem]]
    a = np.repeat(ordem, q)
    desl = np.arange(len(a)) - np.repeat(np.r_[0, np.cumsum(q)[:-1]], q)
    b = ordem[np.repeat(inicio[inv[ordem]], q) + desl]
    fa, fb = a // 3, b // 3
    junto = (normais[fa] * normais[fb]).sum(1) > math.cos(math.radians(angulo))
    a, fb = a[junto], fb[junto]
    soma = np.stack([np.bincount(a, weights=normais[fb, k] * peso[fb], minlength=3 * n) for k in range(3)], axis=1)
    tam = np.linalg.norm(soma, axis=1, keepdims=True)
    return np.where(tam > 1e-12, soma / np.maximum(tam, 1e-12), planas).astype(np.float32)


def salvar_stl(caminho, tris, nome="MeshDeck"):
    """Salva os triângulos como STL binário."""
    arr = np.zeros(len(tris), dtype=STL_DTYPE)
    arr["normal"] = calcular_normais(tris)
    arr["v"] = tris
    cabecalho = nome.encode("ascii", "ignore")[:80].ljust(80, b" ")
    with open(caminho, "wb") as f:
        f.write(cabecalho)
        f.write(struct.pack("<I", len(tris)))
        f.write(arr.tobytes())


def matriz_rotacao(eixo, graus):
    t = math.radians(graus)
    c, s = math.cos(t), math.sin(t)
    if abs(graus % 90) < 1e-9:   # 90°, 180°... sem erro de arredondamento
        c, s = round(c), round(s)
    if eixo == 0:
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float64)
    if eixo == 1:
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float64)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float64)


class Modelo:
    """
    Guarda o modelo original e o estado atual:
      R   = rotação (3x3)       S = escala em cada eixo da peça
      pos = centro da peça na mesa (X, Y). A peça sempre fica apoiada na mesa.
    """

    def __init__(self, tris, caminho, nome=None, nomes_partes=None, rotulos=None):
        self.caminho = caminho
        self.nome = nome or os.path.basename(caminho)
        self.original = tris
        self.versao = 0
        self.oculto = False   # escondida na lista "Peças na mesa"
        self.nomes_partes = nomes_partes   # partes com nome que vieram do arquivo (3MF)
        self.rotulos = rotulos
        self.suaves = None                 # normais suaves, quando ficarem prontas
        self._partes = None                # cache de dividir_em_partes (não muda ao mover/girar)
        self.restaurar()

    def partes(self):
        if self._partes is None:
            self._partes = dividir_em_partes(self.original, self.nomes_partes, self.rotulos)
        return self._partes

    BLOCO = 256          # triângulos por bloco na busca do clique

    def restaurar(self):
        if getattr(self, "base", None) is None:
            pts = self.original.reshape(-1, 3)
            self.base = (self.original - (pts.min(0) + pts.max(0)) / 2).astype(np.float32)
        self.R = np.identity(3)
        self.S = np.ones(3)
        self.pos = np.zeros(2)
        self.recalcular()

    def recalcular(self):
        t = (self.base * self.S.astype(np.float32)) @ self.R.T.astype(np.float32)
        pts = t.reshape(-1, 3)
        mn, mx = pts.min(0).astype(np.float64), pts.max(0).astype(np.float64)
        self.desloc = np.array([(mn[0] + mx[0]) / 2 - self.pos[0], (mn[1] + mx[1]) / 2 - self.pos[1], mn[2]])
        t -= self.desloc.astype(np.float32)
        self.atual = np.ascontiguousarray(t, dtype=np.float32)
        self._normais = self._blocos = None      # só calcula quando alguém precisar
        self.mn, self.mx = mn - self.desloc, mx - self.desloc
        self.dim = mx - mn
        self.versao += 1

    def _so_mover(self, pos):
        """Mudou só o lugar na mesa: não precisa refazer a malha."""
        d = np.array([pos[0] - self.pos[0], pos[1] - self.pos[1], 0.0])
        self.pos = np.asarray(pos, dtype=np.float64).copy()
        self.desloc = self.desloc - d
        self.atual = self.atual + d.astype(np.float32)
        if self._blocos is not None:
            self._blocos = (self._blocos[0] + d.astype(np.float32), self._blocos[1] + d.astype(np.float32))
        self.mn, self.mx = self.mn + d, self.mx + d
        self.versao += 1

    @property
    def normais(self):
        if self._normais is None:
            self._normais = calcular_normais(self.atual)
        return self._normais

    def matriz(self):
        """Matriz 4x4 que leva a peça original (centralizada) para o lugar dela na mesa."""
        G = np.identity(4)
        G[:3, :3] = self.R @ np.diag(self.S)
        G[:3, 3] = -self.desloc
        return G

    def para_gpu(self):
        """(vértices, normais) da peça original: vão uma vez só para a placa de vídeo."""
        pronto, self._gpu_pronto = getattr(self, "_gpu_pronto", None), None
        if pronto is not None:
            return pronto
        if self.suaves is not None:
            return self.base.reshape(-1, 3), self.suaves
        return self.base.reshape(-1, 3), np.repeat(calcular_normais(self.base), 3, axis=0)

    def suavizar(self):
        """Normais suaves (demora um pouco nas peças grandes, por isso roda em segundo plano)."""
        if self.suaves is None and len(self.base) <= SUAVIZAR_ATE:
            self.suaves = normais_suaves(self.base, calcular_normais(self.base))
            return True
        return False

    def preparar(self):
        """Contas pesadas feitas antes, fora da janela (ao abrir o arquivo)."""
        self._gpu_pronto = self.para_gpu()
        self.contorno()
        self._caixas_blocos()

    def contorno(self):
        """Pontos mais de fora da peça: bastam para achar a caixa dela enquanto gira."""
        if getattr(self, "_contorno", None) is None:
            pts = self.base.reshape(-1, 3)
            if len(pts) <= 20000:
                self._contorno = pts
            else:
                k = np.arange(150) + 0.5
                fi, te = np.arccos(1 - k / 150), math.pi * (1 + 5 ** 0.5) * k
                d = np.stack([np.cos(te) * np.sin(fi), np.sin(te) * np.sin(fi), np.cos(fi)]).astype(np.float32)
                pts = np.concatenate([pts[::max(1, len(pts) // 100_000)], pts[pts.argmin(0)], pts[pts.argmax(0)]])
                q = d.T @ pts.T
                self._contorno = pts[np.unique(np.r_[q.argmin(1), q.argmax(1)])]
        return self._contorno

    def _caixas_blocos(self):
        if self._blocos is None:
            ini = np.arange(0, len(self.atual), self.BLOCO)
            self._blocos = (np.minimum.reduceat(self.atual.min(1), ini), np.maximum.reduceat(self.atual.max(1), ini))
        return self._blocos

    def tocar(self, o, d):
        """(distância, triângulo) do primeiro ponto atingido pelo raio, ou None. Testa só os blocos no caminho."""
        with np.errstate(divide="ignore", invalid="ignore"):
            inv = 1.0 / np.where(np.abs(d) < 1e-12, 1e-12, d)
            t1, t2 = (self.mn - 0.01 - o) * inv, (self.mx + 0.01 - o) * inv
            if np.minimum(t1, t2).max() > np.maximum(t1, t2).min():
                return None
            bmn, bmx = self._caixas_blocos()
            t1, t2 = (bmn - 0.01 - o) * inv, (bmx + 0.01 - o) * inv
            blocos = np.flatnonzero(np.minimum(t1, t2).max(1) <= np.maximum(t1, t2).min(1))
        if len(blocos) == 0:
            return None
        idx = (blocos[:, None] * self.BLOCO + np.arange(self.BLOCO)).ravel()
        idx = idx[idx < len(self.atual)]
        r = raio_toca_triangulos(o, d, self.atual[idx], com_indice=True)
        return None if r is None else (r[0], int(idx[r[1]]))

    def definir(self, R=None, S=None, pos=None):
        if R is not None:
            u, _, vt = np.linalg.svd(R)     # mantém a rotação "limpa" depois de muitas mudanças
            self.R = u @ vt
        if S is not None:
            self.S = np.maximum(np.asarray(S, dtype=np.float64), 1e-4)
        if pos is not None and R is None and S is None:
            self._so_mover(pos)
            return
        if pos is not None:
            self.pos = np.asarray(pos, dtype=np.float64).copy()
        self.recalcular()

    def girar(self, eixo, graus):
        self.definir(R=matriz_rotacao(eixo, graus) @ self.R)

    def eixo_local(self, eixo_mundo, R=None):
        """Qual eixo da peça está mais alinhado com o eixo X/Y/Z da mesa."""
        R = self.R if R is None else R
        return int(np.argmax(np.abs(R[eixo_mundo, :])))

    def escala_mundo(self):
        """Escala (%) vista nos eixos X, Y, Z da mesa."""
        return np.array([self.S[self.eixo_local(w)] for w in range(3)])

    @property
    def uniforme(self):
        return bool(np.allclose(self.S, self.S[0], rtol=1e-6))

    def previa(self, R2, S2, pos2):
        """
        Calcula rápido como a peça ficaria com outro R/S/pos, sem refazer a malha.
        Devolve a matriz 4x4 para desenhar e a caixa (mn, mx) resultante.
        """
        S2 = np.maximum(np.asarray(S2, dtype=np.float64), 1e-4)
        R2 = np.asarray(R2, dtype=np.float64)
        if np.allclose(R2, self.R) and np.allclose(S2, self.S):
            mn, mx = self.mn + self.desloc, self.mx + self.desloc
        else:
            q = (self.contorno() * S2.astype(np.float32)) @ R2.T.astype(np.float32)
            mn, mx = q.min(0).astype(np.float64), q.max(0).astype(np.float64)
        d2 = np.array([(mn[0] + mx[0]) / 2 - pos2[0], (mn[1] + mx[1]) / 2 - pos2[1], mn[2]])
        G = np.identity(4)
        G[:3, :3] = R2 @ np.diag(S2)
        G[:3, 3] = -d2
        return {"G": G, "mn": mn - d2, "mx": mx - d2, "dim": mx - mn}


def raio_toca_triangulos(origem, direcao, tris, com_indice=False):
    """Distância até o primeiro triângulo atingido por um raio (ou None). com_indice: (distância, índice)."""
    o = origem.astype(np.float32)
    d = direcao.astype(np.float32)
    v0 = tris[:, 0]
    e1 = tris[:, 1] - v0
    e2 = tris[:, 2] - v0
    p = np.cross(d, e2)
    det = (e1 * p).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.zeros_like(det)
    inv[ok] = 1.0 / det[ok]
    tv = o - v0
    u = (tv * p).sum(1) * inv
    q = np.cross(tv, e1)
    v = (q * d).sum(1) * inv
    t = (e2 * q).sum(1) * inv
    acerto = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
    if not acerto.any():
        return None
    if com_indice:
        idx = np.flatnonzero(acerto)
        k = idx[int(np.argmin(t[idx]))]
        return float(t[k]), int(k)
    return float(t[acerto].min())


def rotacao_entre(a, b):
    """Matriz que gira o vetor a até ficar apontando para b."""
    a, b = _normalizar(np.asarray(a, float)), _normalizar(np.asarray(b, float))
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if c < -0.999999:   # sentidos opostos: meia volta em torno de um eixo perpendicular
        eixo = _normalizar(np.cross(a, [1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.cross(a, [0.0, 1.0, 0.0]))
        return 2 * np.outer(eixo, eixo) - np.identity(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.identity(3) + K + K @ K / (1 + c)


# ---- separar um modelo em partes soltas ----
LIMITE_PARTES = 300


def _componentes(faces, nv):
    """Rótulo do grupo conectado de cada vértice (vértices ligados por arestas ficam juntos)."""
    rot = np.arange(nv, dtype=np.int64)
    a = np.concatenate([faces[:, 0], faces[:, 1]])
    b = np.concatenate([faces[:, 1], faces[:, 2]])
    for _ in range(200):
        ra, rb = rot[a], rot[b]
        menor = np.minimum(ra, rb)
        novo = rot.copy()
        np.minimum.at(novo, ra, menor)
        np.minimum.at(novo, rb, menor)
        while True:   # cada vértice aponta direto para o "chefe" do grupo
            prox = novo[novo]
            if np.array_equal(prox, novo):
                break
            novo = prox
        if np.array_equal(novo, rot):
            break
        rot = novo
    return rot


def dividir_em_partes(tris, nomes=None, rotulos=None, juntar_pedacinhos=True):
    """
    Lista de (nome ou None, índices dos triângulos) de cada parte solta do modelo.
    Se o arquivo já nomeia as partes (3MF), usa essas. Pedacinhos minúsculos (sujeira do arquivo)
    ficam junto da parte mais perto.
    """
    n = len(tris)
    if n == 0:
        return []
    if rotulos is not None and nomes and len(np.unique(rotulos)) > 1:
        return [(nomes[k], np.flatnonzero(rotulos == k)) for k in range(len(nomes)) if (rotulos == k).any()]
    v = np.ascontiguousarray(tris.reshape(-1, 3).astype(np.float32) + np.float32(0.0))   # +0.0 junta -0.0 e 0.0
    chave = v.view(np.dtype((np.void, 12))).ravel()
    _, inv = np.unique(chave, return_inverse=True)
    faces = inv.reshape(-1, 3)
    rot_v = _componentes(faces, int(inv.max()) + 1)
    _, rot = np.unique(rot_v[faces[:, 0]], return_inverse=True)
    qtd = int(rot.max()) + 1
    if qtd == 1:
        return [(None, np.arange(n))]
    ordem = np.argsort(rot, kind="stable")
    inicios = np.flatnonzero(np.r_[True, np.diff(rot[ordem]) != 0])
    mn = np.minimum.reduceat(tris.min(axis=1)[ordem], inicios)
    mx = np.maximum.reduceat(tris.max(axis=1)[ordem], inicios)
    contagem = np.diff(np.r_[inicios, n])
    if juntar_pedacinhos:
        diag = np.linalg.norm(mx - mn, axis=1)
        total = float(np.linalg.norm(tris.reshape(-1, 3).max(0) - tris.reshape(-1, 3).min(0)))
        pequeno = (diag < max(0.5, 0.02 * total)) | (contagem < 4)
        if pequeno.any() and not pequeno.all():
            grandes = np.flatnonzero(~pequeno)
            centros = (mn + mx) / 2
            destino = np.arange(qtd)
            for k in np.flatnonzero(pequeno):
                d = np.linalg.norm(centros[grandes] - centros[k], axis=1)
                destino[k] = grandes[int(np.argmin(d))]
            rot = destino[rot]
    ordem = np.argsort(rot, kind="stable")
    cortes = np.flatnonzero(np.diff(rot[ordem]) != 0) + 1
    partes = np.split(ordem, cortes)
    partes.sort(key=lambda idx: -len(idx))
    return [(None, idx) for idx in partes]


# ---- várias peças + desfazer/refazer ----
class Cena:
    """As peças que estão na mesa, qual está selecionada e o histórico (Ctrl+Z / Ctrl+Y)."""
    LIMITE_HISTORICO = 60

    def __init__(self):
        self.pecas = []
        self.selecionada = None
        self.extras = []        # outras peças selecionadas junto (Ctrl + clique)
        self._desfazer = []
        self._refazer = []

    def grupo(self):
        """A peça selecionada mais as outras marcadas com Ctrl + clique."""
        if self.selecionada is None:
            return []
        return [self.selecionada] + [m for m in self.extras if m is not self.selecionada and m in self.pecas]

    def selecionar(self, modelo, somar=False):
        if modelo is None:
            self.extras = []
            return
        if not somar:
            self.selecionada, self.extras = modelo, []
            return
        grupo = self.grupo()
        if modelo in grupo:            # Ctrl + clique de novo: tira do grupo
            grupo = [m for m in grupo if m is not modelo]
            if grupo:
                self.selecionada, self.extras = grupo[0], grupo[1:]
            return
        self.extras = grupo
        self.selecionada = modelo

    def estado(self):
        return ([(m, m.R.copy(), m.S.copy(), m.pos.copy()) for m in self.pecas], self.selecionada)

    def registrar(self):
        """Chamar ANTES de qualquer mudança, para poder desfazer depois."""
        self._desfazer.append(self.estado())
        if len(self._desfazer) > self.LIMITE_HISTORICO:
            self._desfazer.pop(0)
        self._refazer.clear()

    def _aplicar(self, est):
        lista, sel = est
        self.pecas = [item[0] for item in lista]
        for m, R, S, pos in lista:
            if not (np.array_equal(m.R, R) and np.array_equal(m.S, S) and np.array_equal(m.pos, pos)):
                m.R, m.S, m.pos = R.copy(), S.copy(), pos.copy()
                m.recalcular()
        self.selecionada = sel if any(sel is m for m in self.pecas) else (self.pecas[0] if self.pecas else None)
        self.extras = [m for m in self.extras if any(m is p for p in self.pecas)]

    def desfazer(self):
        if not self._desfazer:
            return False
        self._refazer.append(self.estado())
        self._aplicar(self._desfazer.pop())
        return True

    def refazer(self):
        if not self._refazer:
            return False
        self._desfazer.append(self.estado())
        self._aplicar(self._refazer.pop())
        return True

    def limites(self):
        if not self.pecas:
            return None, None
        mn = np.min([m.mn for m in self.pecas], axis=0)
        mx = np.max([m.mx for m in self.pecas], axis=0)
        return mn, mx

    def adicionar(self, modelo, folga=5.0):
        """Coloca a peça nova à direita das que já estão na mesa."""
        if self.pecas:
            _, mx = self.limites()
            modelo.definir(pos=np.array([mx[0] + folga + modelo.dim[0] / 2, 0.0]))
        self.pecas.append(modelo)
        self.selecionada = modelo
        self.extras = []

    def remover(self, modelo):
        self.pecas = [m for m in self.pecas if m is not modelo]
        self.extras = [m for m in self.extras if m is not modelo]
        if self.selecionada is modelo:
            if self.extras:
                self.selecionada = self.extras.pop(0)
            else:
                self.selecionada = self.pecas[-1] if self.pecas else None

    def organizar(self, largura, folga=5.0):
        """Espalha as peças em fileiras, sem encostar uma na outra, centralizadas na mesa."""
        if not self.pecas:
            return
        itens = sorted(self.pecas, key=lambda m: -m.dim[1])
        x = y = altura_linha = 0.0
        lugares = []
        for m in itens:
            w, d = m.dim[0], m.dim[1]
            if x > 0 and x + w > largura:
                x = 0.0
                y += altura_linha + folga
                altura_linha = 0.0
            lugares.append((m, np.array([x + w / 2, y + d / 2]), w, d))
            x += w + folga
            altura_linha = max(altura_linha, d)
        mn = np.min([p - [w / 2, d / 2] for _, p, w, d in lugares], axis=0)
        mx = np.max([p + [w / 2, d / 2] for _, p, w, d in lugares], axis=0)
        centro = (mn + mx) / 2
        for m, p, _, _ in lugares:
            m.definir(pos=p - centro)


# ---- salvar e abrir a mesa inteira ----
EXT_MESA = ".meshdeck"


def salvar_mesa(caminho, pecas):
    """
    Guarda a mesa num arquivo só (um .zip com outro nome): as peças vão junto, então ele abre mesmo que os
    arquivos originais mudem de lugar. Peças duplicadas são guardadas uma vez.
    """
    malhas, lista = {}, []
    temp = caminho + ".tmp"
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        def guardar(nome, arr):
            with z.open(nome, "w", force_zip64=True) as f:
                np.lib.format.write_array(f, np.ascontiguousarray(arr), allow_pickle=False)
        for m in pecas:
            chave = id(m.original)
            if chave not in malhas:
                malhas[chave] = f"malha_{len(malhas)}"
                guardar(malhas[chave] + ".npy", m.original)
                if m.rotulos is not None:
                    guardar(malhas[chave] + "_partes.npy", m.rotulos)
            lista.append({"malha": malhas[chave], "nome": m.nome, "caminho": m.caminho, "R": m.R.tolist(),
                          "S": m.S.tolist(), "pos": m.pos.tolist(), "oculto": bool(m.oculto),
                          "partes": m.nomes_partes if m.rotulos is not None else None})
        z.writestr("mesa.json", json.dumps({"versao": 1, "pecas": lista}, ensure_ascii=False))
    os.replace(temp, caminho)      # só troca o arquivo antigo depois que o novo ficou inteiro


def ler_mesa(caminho):
    """Peças de uma mesa salva, cada uma no seu lugar."""
    try:
        with zipfile.ZipFile(caminho) as z:
            dados = json.loads(z.read("mesa.json").decode("utf-8"))
            malhas = {}

            def malha(nome):
                if nome not in malhas:
                    with z.open(nome) as f:
                        malhas[nome] = np.lib.format.read_array(f, allow_pickle=False)
                return malhas[nome]
            pecas = []
            for d in dados["pecas"]:
                rot = malha(d["malha"] + "_partes.npy") if d.get("partes") else None
                m = Modelo(np.asarray(malha(d["malha"] + ".npy"), dtype=np.float32).reshape(-1, 3, 3),
                           str(d.get("caminho") or caminho), str(d["nome"]), d.get("partes"), rot)
                m.definir(R=np.array(d["R"], dtype=np.float64).reshape(3, 3), S=np.array(d["S"], dtype=np.float64),
                          pos=np.array(d["pos"], dtype=np.float64))
                m.oculto = bool(d.get("oculto"))
                pecas.append(m)
    except (KeyError, ValueError, TypeError, zipfile.BadZipFile) as ex:
        raise ValueError(T("Este arquivo de mesa está corrompido ou não é do MeshDeck.")) from ex
    if not pecas:
        raise ValueError(T("Esta mesa está vazia."))
    return pecas


# ---- arquivos .zip ----
LIMITE_ZIP = 1024 * 1024 * 1024  # 1 GB por peça


def pasta_temporaria(sub):
    import tempfile
    p = os.path.join(tempfile.gettempdir(), "VisualizadorSTL", sub)
    os.makedirs(p, exist_ok=True)
    return p


def modelos_no_zip(caminho):
    with zipfile.ZipFile(caminho) as z:
        return [i.filename for i in z.infolist()
                if not i.is_dir() and i.filename.lower().endswith(FORMATOS)
                and "__macosx" not in i.filename.lower() and i.file_size <= LIMITE_ZIP]


def extrair_do_zip(caminho, membros, destino):
    """Copia as peças escolhidas do zip para uma pasta temporária, com nomes seguros."""
    saida = []
    with zipfile.ZipFile(caminho) as z:
        for i, membro in enumerate(membros):
            base = re.sub(r"[^\w.\- ]", "_", os.path.basename(membro)) or f"peca{i}.stl"
            alvo = os.path.join(destino, f"{i:03d}_{base}")
            with open(alvo, "wb") as f:
                f.write(z.read(membro))
            saida.append((membro, alvo))
    return saida


def carregar_para_miniatura(caminho):
    """Lê o modelo (ou o primeiro modelo de dentro de um .zip)."""
    if caminho.lower().endswith(".zip"):
        membros = modelos_no_zip(caminho)
        if not membros:
            raise ValueError("zip sem modelos")
        import tempfile
        fd, temp = tempfile.mkstemp(suffix=os.path.splitext(membros[0])[1], dir=pasta_temporaria("miniaturas"))
        os.close(fd)
        try:
            with zipfile.ZipFile(caminho) as z, open(temp, "wb") as f:
                f.write(z.read(membros[0]))
            return carregar_modelo(temp)
        finally:
            try:
                os.remove(temp)
            except OSError:
                pass
    return carregar_modelo(caminho)


# ---- miniaturas (desenhadas só com numpy, sem placa de vídeo) ----
BRILHO_MINIATURA = 1.15   # luz mais forte que a miniatura guarda (255 = 1,15)


def tingir(cinza, cor):
    """Miniatura neutra (tam, tam, 2: luz e transparência) -> RGBA na cor escolhida."""
    luz = cinza[..., 0].astype(np.float32) * BRILHO_MINIATURA
    out = np.empty(cinza.shape[:2] + (4,), dtype=np.uint8)
    for k in range(3):
        out[..., k] = np.minimum(luz * cor[k], 255.0)
    out[..., 3] = cinza[..., 1]
    return out


def miniatura(tris, tam=160, yaw=-55.0, pitch=28.0):
    """Desenha o modelo em vista isométrica, sem cor: (tam, tam, 2) em uint8 = luz e transparência."""
    t = np.asarray(tris, dtype=np.float32).reshape(-1, 3, 3)
    rng = np.random.default_rng(0)
    if len(t) > 1_500_000:
        t = t[rng.permutation(len(t))[:1_500_000]]
    y, p = math.radians(yaw), math.radians(pitch)
    d = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
    s = np.cross(-d, [0.0, 0.0, 1.0])
    s /= np.linalg.norm(s)
    u = np.cross(s, -d)
    B = np.stack([s, u, d]).astype(np.float32)
    q = t @ B.T
    pts = q.reshape(-1, 3)
    mn, mx = pts.min(0), pts.max(0)
    S = tam * 2   # desenha no dobro e reduz (bordas suaves)
    esc = S * 0.86 / max(float(mx[0] - mn[0]), float(mx[1] - mn[1]), 1e-9)
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    X = (q[..., 0] - cx) * esc + S / 2
    Y = S / 2 - (q[..., 1] - cy) * esc
    Z = q[..., 2]

    n = calcular_normais(t) @ B.T
    n[n[:, 2] < 0] *= -1
    l1 = np.array([-0.4, 0.6, 1.0], dtype=np.float32)
    l1 /= np.linalg.norm(l1)
    l2 = np.array([0.6, -0.4, 0.5], dtype=np.float32)
    l2 /= np.linalg.norm(l2)
    luz = np.clip(0.24 + 0.72 * np.maximum(n @ l1, 0) + 0.28 * np.maximum(n @ l2, 0), 0, 1.15)

    e1x, e1y = X[:, 1] - X[:, 0], Y[:, 1] - Y[:, 0]
    e2x, e2y = X[:, 2] - X[:, 0], Y[:, 2] - Y[:, 0]
    area = 0.5 * np.abs(e1x * e2y - e1y * e2x)
    # triângulos grandes: pintados pixel por pixel (sorteando pontos sobrariam furos)
    grandes = np.flatnonzero(area > 400)
    exatos = []
    for g in (grandes if len(grandes) <= 4000 else ()):
        x0, x1 = max(0, int(X[g].min())), min(S - 1, int(X[g].max()) + 1)
        y0, y1 = max(0, int(Y[g].min())), min(S - 1, int(Y[g].max()) + 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        det = float(e1x[g] * e2y[g] - e2x[g] * e1y[g])
        b1 = ((gx - X[g, 0]) * e2y[g] - (gy - Y[g, 0]) * e2x[g]) / det
        b2 = ((gy - Y[g, 0]) * e1x[g] - (gx - X[g, 0]) * e1y[g]) / det
        d_ = (b1 >= -1e-4) & (b2 >= -1e-4) & (b1 + b2 <= 1.0001)
        exatos.append((gx[d_], gy[d_], Z[g, 0] + b1[d_] * (Z[g, 1] - Z[g, 0]) + b2[d_] * (Z[g, 2] - Z[g, 0]),
                       np.full(int(d_.sum()), luz[g])))
    k = np.clip(np.ceil(area * 4.0), 1, 20000).astype(np.int64)
    if exatos:
        k[grandes] = 0
    total = int(k.sum())
    if total > 3_000_000:
        k = np.maximum(1, (k * (3_000_000 / total)).astype(np.int64))
    idx = np.repeat(np.arange(len(t)), k)
    r1 = rng.random(len(idx), dtype=np.float32)
    r2 = rng.random(len(idx), dtype=np.float32)
    fora = r1 + r2 > 1
    r1[fora], r2[fora] = 1 - r1[fora], 1 - r2[fora]

    def ponto(A):
        a = A[idx]
        return a[:, 0] + r1 * (a[:, 1] - a[:, 0]) + r2 * (a[:, 2] - a[:, 0])

    px = np.concatenate([ponto(X), X.ravel()])
    py = np.concatenate([ponto(Y), Y.ravel()])
    pz = np.concatenate([ponto(Z), Z.ravel()])
    pl = np.concatenate([luz[idx], np.repeat(luz, 3)])
    if exatos:
        px, py, pz, pl = (np.concatenate([a] + [e[i] for e in exatos]).astype(np.float32)
                          for i, a in enumerate((px, py, pz, pl)))
    ix, iy = px.astype(np.int64), py.astype(np.int64)
    ok = (ix >= 0) & (ix < S) & (iy >= 0) & (iy < S)
    pix, pz, pl = iy[ok] * S + ix[ok], pz[ok], pl[ok]
    fundo = np.full(S * S, -np.inf, dtype=pz.dtype)   # por pixel, fica só o ponto mais perto
    np.maximum.at(fundo, pix, pz)
    vis = pz >= fundo[pix]

    img = np.zeros((S * S, 2), dtype=np.float32)
    img[pix[vis], 0] = np.clip(pl[vis], 0, BRILHO_MINIATURA)
    img[pix[vis], 1] = 1.0
    img = img.reshape(S, S, 2)

    # tapa furinhos de 1 pixel
    a = img[..., 1]
    pad = np.pad(img, ((1, 1), (1, 1), (0, 0)))
    viz = sum(pad[1 + dy:S + 1 + dy, 1 + dx:S + 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)
              if dy or dx)
    furo = (a == 0) & (viz[..., 1] >= 5)
    img[furo, 0] = viz[furo, 0] / viz[furo, 1]
    img[furo, 1] = 1.0

    # reduz pela metade (média de 2x2)
    img = img.reshape(tam, 2, tam, 2, 2)
    soma = img[..., 1].sum(axis=(1, 3))
    luz = (img[..., 0] * img[..., 1]).sum(axis=(1, 3)) / np.maximum(soma, 1e-6)
    out = np.dstack([luz / BRILHO_MINIATURA, soma / 4])
    return np.ascontiguousarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


# ===========================================================================
#  PARTE 2 - JANELA
# ===========================================================================

import html
import errno
import time
import copy
import shutil
from collections import OrderedDict
import hashlib
import tempfile
import threading
import urllib.request
import subprocess

import OpenGL
OpenGL.ERROR_CHECKING = False
from OpenGL import GL as gl
from PySide6.QtOpenGL import QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat

from PySide6.QtCore import (Qt, QSettings, QTimer, Signal, QObject, QThreadPool, QSize, QLocale,
                            QProcess, QRectF, QEvent, QMimeData, QUrl, QByteArray, QFile, QPoint, QPointF, QRect,
                            QVariantAnimation, QEasingCurve, QEventLoop)
from PySide6.QtGui import (QGuiApplication, QFontMetrics, QTextLayout, QTextOption, QSurfaceFormat, QColor, QIcon, QAction, QKeySequence, QPalette, QImage,
                           QPixmap, QPainter, QFont, QCursor, QPen, QDrag, QBrush, QShortcut, QPainterPath, QDesktopServices, QActionGroup)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QToolButton, QDoubleSpinBox,
    QCheckBox, QComboBox, QGroupBox, QGridLayout, QVBoxLayout, QHBoxLayout, QScrollArea,
    QFileDialog, QMessageBox, QColorDialog, QFrame, QListWidget, QListWidgetItem,
    QListView, QAbstractItemView, QLineEdit, QMenu, QDialog, QDialogButtonBox, QStackedWidget,
    QButtonGroup, QSizePolicy, QSlider, QTabBar, QSplitter, QStyledItemDelegate, QProgressDialog,
    QToolTip, QTreeWidget, QTreeWidgetItem, QTreeWidgetItemIterator, QProgressBar, QAbstractButton, QStyle, QStyleOptionViewItem,
)

AUTOR = "DarkDragonal"
LINK_GITHUB = "https://github.com/DarkDragonal/meshdeck"
LINK_KOFI = "https://ko-fi.com/darkdragonal"
APP_NOME = "MeshDeck"
MESA_PADRAO = (220.0, 220.0, 250.0)
FORMATOS_EXPORTAR = {"stl": "STL (.stl)…", "3mf": "3MF (.3mf)…", "obj": "OBJ (.obj)…", "ply": "PLY (.ply)…"}   # mesa genérica (largura, profundidade, altura em mm)   # nome do programa (não se traduz)
# as pastas de dados e as configurações continuam com o nome antigo "VisualizadorSTL"
# para quem atualizar não perder o cache de miniaturas nem as preferências
VERSAO = "1.11.1"
COR_DESTAQUE = "#00ae9b"
CORES_EIXOS = ((0.95, 0.32, 0.32), (0.36, 0.86, 0.36), (0.38, 0.58, 1.0))
COR_HOVER = (1.0, 0.85, 0.2)
TAM_MINIATURA = 256

# ---- encaixes para outros programas ----
# Um programa que use o MeshDeck por dentro pode acrescentar opções aos menus do botão direito
# sem alterar este arquivo, pondo funções nestas listas:
#   EXTRAS_MENU_MESA:     funcao(janela, menu)    -> menu da mesa (visualizador)
#   EXTRAS_MENU_ARQUIVOS: funcao(menu, caminhos)  -> menu dos modelos da biblioteca
# Cada função adiciona as ações dela no menu (menu.addAction(texto, callback)).
EXTRAS_MENU_MESA = []
EXTRAS_MENU_ARQUIVOS = []


def _aplicar_extras(lista, *args):
    for funcao in list(lista):
        try:
            funcao(*args)
        except Exception as ex:   # um encaixe com problema não pode derrubar o menu
            _registrar_erro(f"encaixe de menu {getattr(funcao, '__name__', funcao)}: {ex!r}")


# ---- fatiador (para quem imprime em 3D) ----
# Fatiadores conhecidos e onde costumam ser instalados no Windows ("*" = qualquer versão).
FATIADORES = [
    ("OrcaSlicer", [r"{PF}\OrcaSlicer\orca-slicer.exe", r"{PF}\OrcaSlicer\OrcaSlicer.exe",
                    r"{LAD}\Programs\OrcaSlicer\orca-slicer.exe"]),
    ("PrusaSlicer", [r"{PF}\Prusa3D\PrusaSlicer\prusa-slicer.exe", r"{PF}\PrusaSlicer\prusa-slicer.exe"]),
    ("Bambu Studio", [r"{PF}\Bambu Studio\bambu-studio.exe"]),
    ("UltiMaker Cura", [r"{PF}\UltiMaker Cura*\UltiMaker-Cura.exe", r"{PF}\Ultimaker Cura*\Ultimaker-Cura.exe",
                        r"{PF}\Ultimaker Cura*\Cura.exe"]),
    ("SuperSlicer", [r"{PF}\SuperSlicer\superslicer.exe", r"{PF}\SuperSlicer*\superslicer.exe"]),
    ("Creality Print", [r"{PF}\Creality\Creality Print*\CrealityPrint.exe"]),
    ("CHITUBOX", [r"{PF}\CHITUBOX\CHITUBOX.exe", r"{PF}\CHITUBOX*\CHITUBOX*.exe", r"{PF}\CHITUBOX_Basic\CHITUBOX*.exe"]),
    ("Lychee Slicer", [r"{LAD}\Programs\lychee-slicer\Lychee Slicer.exe", r"{PF}\Mango3D\Lychee*\Lychee*.exe",
                       r"{PF}\Lychee Slicer\Lychee Slicer.exe"]),
]
FATIADORES_NOMES = [n for n, _ in FATIADORES]
FORMATOS_FATIADOR = (".stl", ".3mf", ".obj", ".ply")


def procurar_fatiador(nome):
    """Procura o executável de um fatiador conhecido nas pastas de instalação comuns."""
    import glob
    lugares = {"PF": [os.environ.get("ProgramFiles", r"C:\Program Files"),
                      os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")],
               "LAD": [os.environ.get("LOCALAPPDATA", "")]}
    for n, padroes in FATIADORES:
        if n != nome:
            continue
        for padrao in padroes:
            chave = "PF" if padrao.startswith("{PF}") else "LAD"
            for base in lugares[chave]:
                if base:
                    achados = sorted(glob.glob(padrao.replace("{" + chave + "}", base)), reverse=True)
                    if achados:
                        return achados[0]
    return None


def fatiadores_instalados():
    return [n for n in FATIADORES_NOMES if procurar_fatiador(n)]


# ---- configurações: na pasta do programa ----
# Ficam em "Dados", ao lado do MeshDeck.exe: vão junto no OneDrive ou no pendrive e continuam lá depois de formatar.
# Um arquivo por usuário do Windows, para uma pasta compartilhada não misturar as pessoas. O Registro guarda uma cópia:
# é dela que elas voltam quando a pessoa baixa uma versão nova em outra pasta.
_ARQUIVO_CFG = None                                         # None: ainda não decidiu. "": só o Registro


def _cfg_registro():
    return QSettings("VisualizadorSTL", "VisualizadorSTL")


def _copiar_cfg(de, para):
    for k in de.allKeys():
        para.setValue(k, de.value(k))
    para.sync()


def arquivo_cfg(pasta=None):
    """O arquivo de configurações deste usuário, ou "" quando a pasta do programa não serve (loja, .zip aberto direto, sem permissão)."""
    if pasta is None:
        pasta = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
        if instalado_pela_loja():
            return ""
    try:
        temp = os.path.normcase(os.path.realpath(tempfile.gettempdir()))
        if os.path.normcase(os.path.realpath(pasta)).startswith(temp + os.sep):
            return ""
        dados = os.path.join(pasta, "Dados")
        os.makedirs(dados, exist_ok=True)
        teste = os.path.join(dados, f".teste-{os.getpid()}")
        with open(teste, "w"):
            pass
        os.remove(teste)
    except OSError:
        return ""
    usuario = re.sub(r'[\\/:*?"<>|\s]+', "_", os.environ.get("USERNAME") or os.environ.get("USER") or "").strip("._") or "config"
    return os.path.join(dados, usuario + ".ini")


def abrir_cfg():
    global _ARQUIVO_CFG
    if _ARQUIVO_CFG is None:
        _ARQUIVO_CFG = arquivo_cfg()
        if _ARQUIVO_CFG and not os.path.exists(_ARQUIVO_CFG):
            velho = _cfg_registro()
            if velho.allKeys():
                novo = QSettings(_ARQUIVO_CFG, QSettings.IniFormat)
                _copiar_cfg(velho, novo)
                if novo.status() != QSettings.NoError:
                    _ARQUIVO_CFG = ""
    return QSettings(_ARQUIVO_CFG, QSettings.IniFormat) if _ARQUIVO_CFG else _cfg_registro()


def guardar_copia_cfg(cfg):
    """Ao fechar: a cópia no Registro."""
    cfg.sync()
    if _ARQUIVO_CFG:
        _copiar_cfg(cfg, _cfg_registro())


def ler_fatiador():
    """(nome, executável escolhido ou "")."""
    c = abrir_cfg()
    nome = str(c.value("fatiador_nome", "") or "")
    if not nome:
        instalados = fatiadores_instalados()
        nome = instalados[0] if instalados else "OrcaSlicer"
    return nome, str(c.value("fatiador_exe", "") or "")


def gravar_fatiador(nome, exe=""):
    c = abrir_cfg()
    c.setValue("fatiador_nome", nome)
    c.setValue("fatiador_exe", exe)
    c.sync()


def exe_fatiador():
    """(nome, executável ou None) do fatiador escolhido em Configurações."""
    nome, exe = ler_fatiador()
    if exe and os.path.isfile(exe):
        return nome, exe
    return nome, procurar_fatiador(nome)


def localizar_fatiador(parent):
    """Pede o executável do fatiador (quando ele não está numa pasta conhecida)."""
    arq, _ = QFileDialog.getOpenFileName(parent, T("Onde está o fatiador?"),
                                         os.environ.get("ProgramFiles", ""), T("Programas") + " (*.exe)")
    if not arq:
        return None
    base = os.path.splitext(os.path.basename(arq))[0].lower()
    nome = next((n for n in FATIADORES_NOMES if n.split()[0].lower() in base), os.path.splitext(os.path.basename(arq))[0])
    gravar_fatiador(nome, arq)
    return nome, arq


def _exe_fatiador_ou_perguntar(parent):
    nome, exe = exe_fatiador()
    if exe is None:
        QMessageBox.information(parent, nome_app(), T("{f} não foi encontrado neste computador. Indique onde está o "
                                                      "programa.", f=nome))
        r = localizar_fatiador(parent)
        if r is None:
            return nome, None
        nome, exe = r
    return nome, exe


def abrir_no_fatiador(parent, caminhos):
    """Abre os arquivos no fatiador escolhido em Configurações."""
    nome, exe = _exe_fatiador_ou_perguntar(parent)
    if exe is None:
        return False
    try:
        subprocess.Popen([exe, *caminhos])
    except Exception as ex:
        QMessageBox.warning(parent, nome_app(), T("Não foi possível abrir no {f}: {e}", f=nome, e=ex))
        return False
    return True


def salvar_3mf(caminho, pecas):
    """pecas = lista de (nome, triângulos). Junta vértices repetidos para o fatiador ver a malha fechada."""
    from xml.sax.saxutils import quoteattr
    objetos, itens = [], []
    for i, (nome, tris) in enumerate(pecas, start=1):
        v = np.asarray(tris, dtype=np.float32).reshape(-1, 3)
        unicos, inv = np.unique(v, axis=0, return_inverse=True)
        faces = inv.reshape(-1, 3)
        faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
        vtxt = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in unicos.tolist())
        ttxt = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in faces.tolist())
        objetos.append(f'<object id="{i}" name={quoteattr(nome)} type="model"><mesh><vertices>{vtxt}</vertices>'
                       f'<triangles>{ttxt}</triangles></mesh></object>')
        itens.append(f'<item objectid="{i}"/>')
    modelo = ('<?xml version="1.0" encoding="UTF-8"?>\n'
              '<model unit="millimeter" xml:lang="en-US" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
              f'<resources>{"".join(objetos)}</resources><build>{"".join(itens)}</build></model>')
    tipos = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
             '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipos)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", modelo)


def _malha_indexada(tris):
    """Junta vértices repetidos: devolve (vértices, faces) e descarta triângulos degenerados."""
    v = np.asarray(tris, dtype=np.float32).reshape(-1, 3)
    unicos, inv = np.unique(v, axis=0, return_inverse=True)
    faces = inv.reshape(-1, 3)
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    return unicos, faces


def salvar_obj(caminho, pecas):
    """pecas = lista de (nome, triângulos). Cada peça vira um objeto 'o' no mesmo .obj."""
    linhas, base = [f"# {APP_NOME}\n"], 1
    for nome, tris in pecas:
        vert, faces = _malha_indexada(tris)
        linhas.append("o " + (re.sub(r"\s+", "_", os.path.splitext(nome)[0]) or "modelo") + "\n")
        linhas.extend(f"v {a:.5f} {b:.5f} {c:.5f}\n" for a, b, c in vert.tolist())
        linhas.extend(f"f {a + base} {b + base} {c + base}\n" for a, b, c in faces.tolist())
        base += len(vert)
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(linhas)


def salvar_ply(caminho, tris):
    """PLY binário (little endian) com vértices compartilhados."""
    vert, faces = _malha_indexada(tris)
    cab = (f"ply\nformat binary_little_endian 1.0\ncomment {APP_NOME}\n"
           f"element vertex {len(vert)}\nproperty float x\nproperty float y\nproperty float z\n"
           f"element face {len(faces)}\nproperty list uchar int vertex_indices\nend_header\n")
    reg = np.zeros(len(faces), dtype=[("n", "u1"), ("i", "<i4", (3,))])
    reg["n"] = 3
    reg["i"] = faces
    with open(caminho, "wb") as f:
        f.write(cab.encode("ascii"))
        f.write(vert.astype("<f4").tobytes())
        f.write(reg.tobytes())


EXTENSOES_ABRIR = FORMATOS + (".zip", EXT_MESA)


def nome_app():
    return APP_NOME


def filtro_arquivos():
    t = T("Modelos 3D")
    return (f"{t} (*.stl *.3mf *.obj *.ply *.zip *{EXT_MESA});;{T('Mesa do MeshDeck')} (*{EXT_MESA});;STL (*.stl);;3MF (*.3mf);;OBJ (*.obj);;PLY (*.ply);;"
            f"ZIP (*.zip);;{T('Todos os arquivos')} (*.*)")


def data_hora(ts):
    return time.strftime(idiomas.FORMATO_DATA.get(idiomas.atual(), "%d/%m/%Y %H:%M"), time.localtime(ts))


def caminho_recurso(nome):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, nome)


def pasta_dados(sub=None):
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    p = os.path.join(base, "VisualizadorSTL", sub) if sub else os.path.join(base, "VisualizadorSTL")
    os.makedirs(p, exist_ok=True)
    return p


def num(v, casas=1):
    """Formata número no jeito do idioma escolhido (1.234,5 / 1,234.5 ...)."""
    dec, mil = idiomas.SEPARADORES.get(idiomas.atual(), (",", "."))
    s = f"{v:,.{casas}f}"
    return s.replace(",", "\x00").replace(".", dec).replace("\x00", mil)


def _normalizar(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def matriz_perspectiva(fov_graus, aspecto, perto, longe):
    f = 1.0 / math.tan(math.radians(fov_graus) / 2)
    return np.array([
        [f / aspecto, 0, 0, 0],
        [0, f, 0, 0],
        [0, 0, (longe + perto) / (perto - longe), 2 * longe * perto / (perto - longe)],
        [0, 0, -1, 0],
    ], dtype=np.float64)


def matriz_olhar(olho, alvo, cima):
    f = _normalizar(alvo - olho)
    s = _normalizar(np.cross(f, cima))
    u = np.cross(s, f)
    m = np.identity(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[0, 3], m[1, 3], m[2, 3] = -np.dot(s, olho), -np.dot(u, olho), np.dot(f, olho)
    return m


def _dist_ponto_segmento(p, a, b):
    ab = b - a
    t = 0.0 if np.dot(ab, ab) < 1e-9 else max(0.0, min(1.0, np.dot(p - a, ab) / np.dot(ab, ab)))
    return float(np.linalg.norm(p - (a + ab * t)))


# ---------------------------------------------------------------------------
#  Área 3D
# ---------------------------------------------------------------------------
def formato_gl():
    fmt = QSurfaceFormat()
    fmt.setDepthBufferSize(24)
    fmt.setSamples(4)
    return fmt


VS_PECA = """#version 120
varying vec3 N; varying vec3 P;
void main() {
    N = gl_NormalMatrix * gl_Normal;
    P = (gl_ModelViewMatrix * gl_Vertex).xyz;
    gl_Position = ftransform();
}"""
FS_PECA = """#version 120
varying vec3 N; varying vec3 P;
uniform vec3 cor; uniform vec3 cima;
void main() {
    vec3 n = normalize(N);
    vec3 v = normalize(-P);
    if (dot(n, v) < 0.0) n = -n;
    vec3 l1 = normalize(vec3(-0.45, 0.65, 0.9));
    vec3 l2 = normalize(vec3(0.75, 0.05, 0.55));
    float ceu = 0.5 + 0.5 * dot(n, cima);
    vec3 luz = mix(vec3(0.17, 0.17, 0.20), vec3(0.36, 0.38, 0.42), ceu);
    luz += vec3(0.62, 0.61, 0.59) * max(dot(n, l1), 0.0);
    luz += vec3(0.16, 0.17, 0.20) * max(dot(n, l2), 0.0);
    float brilho = pow(max(dot(n, normalize(l1 + v)), 0.0), 42.0) * 0.20;
    float borda = pow(1.0 - max(dot(n, v), 0.0), 3.0) * (0.10 + 0.14 * ceu);
    gl_FragColor = vec4(cor * luz + vec3(brilho) + (cor * 0.6 + 0.4) * borda, 1.0);
}"""
VS_SOMBRA = """#version 120
varying float z;
void main() { z = gl_Vertex.w; vec4 p = gl_ModelViewMatrix * gl_Vertex; z = p.z; gl_Position = ftransform(); }"""
FS_SOMBRA = """#version 120
varying float z; uniform float alcance;
void main() { float a = exp(-max(-z, 0.0) / alcance); gl_FragColor = vec4(a, a, a, a); }"""
VS_TELA = """#version 120
varying vec2 uv;
void main() { uv = gl_Vertex.xy * 0.5 + 0.5; gl_Position = vec4(gl_Vertex.xy, 0.0, 1.0); }"""
FS_BORRAR = """#version 120
varying vec2 uv; uniform sampler2D tex; uniform vec2 passo;
void main() {
    vec4 s = vec4(0.0); float t = 0.0;
    for (int i = -8; i <= 8; i++) { float w = exp(-float(i * i) / 28.0); s += texture2D(tex, uv + passo * float(i)) * w; t += w; }
    gl_FragColor = s / t;
}"""
FS_CONTORNO = """#version 120
varying vec2 uv; uniform sampler2D tex; uniform vec2 px; uniform vec3 cor;
void main() {
    float eu = texture2D(tex, uv).r; float dif = 0.0;
    for (int i = 0; i < 16; i++) {
        float a = float(i) * 0.3926991; float r = (i - (i / 2) * 2 == 0) ? 1.0 : 2.0;
        float o = texture2D(tex, uv + vec2(cos(a), sin(a)) * px * r).r;
        if (o > eu + 0.002) dif += 1.0;
    }
    if (dif < 0.5) discard;
    gl_FragColor = vec4(cor, min(1.0, dif / 5.0));
}"""


class Pintor:
    """Programas de desenho da placa de vídeo. Se a placa não aceitar, fica o desenho simples de antes."""

    def __init__(self):
        self.ok = False
        try:
            self.peca = self._programa(VS_PECA, FS_PECA)
            self.sombra = self._programa(VS_SOMBRA, FS_SOMBRA)
            self.borrar = self._programa(VS_TELA, FS_BORRAR)
            self.contorno = self._programa(VS_TELA, FS_CONTORNO)
            self.ok = True
        except Exception as ex:
            _registrar_erro(f"placa de vídeo sem shaders, usando o desenho simples: {ex!r}")

    @staticmethod
    def _programa(vs, fs):
        prog = gl.glCreateProgram()
        for tipo, fonte in ((gl.GL_VERTEX_SHADER, vs), (gl.GL_FRAGMENT_SHADER, fs)):
            sh = gl.glCreateShader(tipo)
            gl.glShaderSource(sh, fonte)
            gl.glCompileShader(sh)
            if not gl.glGetShaderiv(sh, gl.GL_COMPILE_STATUS):
                raise RuntimeError(gl.glGetShaderInfoLog(sh))
            gl.glAttachShader(prog, sh)
            gl.glDeleteShader(sh)
        gl.glLinkProgram(prog)
        if not gl.glGetProgramiv(prog, gl.GL_LINK_STATUS):
            raise RuntimeError(gl.glGetProgramInfoLog(prog))
        return prog

    @staticmethod
    def valor(prog, nome, *v):
        onde = gl.glGetUniformLocation(prog, nome)
        (gl.glUniform1f, gl.glUniform2f, gl.glUniform3f)[len(v) - 1](onde, *[float(x) for x in v])

    def usar_peca(self, cor, vis):
        gl.glUseProgram(self.peca)
        self.valor(self.peca, "cor", *cor)
        self.valor(self.peca, "cima", *vis[:3, 2])

    @staticmethod
    def tela_cheia():
        gl.glBegin(gl.GL_QUADS)
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            gl.glVertex2f(x, y)
        gl.glEnd()


def triangulos_vbo(vbo, qtd):
    gl.glEnableClientState(gl.GL_VERTEX_ARRAY)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo[0])
    gl.glVertexPointer(3, gl.GL_FLOAT, 0, None)
    gl.glEnableClientState(gl.GL_NORMAL_ARRAY)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo[1])
    gl.glNormalPointer(gl.GL_FLOAT, 0, None)
    gl.glDrawArrays(gl.GL_TRIANGLES, 0, qtd)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
    gl.glDisableClientState(gl.GL_VERTEX_ARRAY)
    gl.glDisableClientState(gl.GL_NORMAL_ARRAY)


def criar_vbo(v, n):
    v, n = np.ascontiguousarray(v, dtype=np.float32), np.ascontiguousarray(n, dtype=np.float32)
    vbo = gl.glGenBuffers(2)
    for b, dados in zip(vbo, (v, n)):
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, b)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, dados.nbytes, dados, gl.GL_STATIC_DRAW)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
    return vbo


class Visor(QOpenGLWidget):
    FOV = 35.0
    VISTAS = {"iso": (-55.0, 28.0), "frente": (-90.0, 0.0), "topo": (-90.0, 89.0),
              "lado": (0.0, 0.0), "tras": (90.0, 0.0)}
    PONTA = 0.24   # tamanho da ponta da seta (fração do comprimento)

    alterado = Signal()            # uma peça mudou (fim de um arrasto)
    previa_mudou = Signal(object)  # medidas durante o arrasto
    selecao_mudou = Signal()
    ferramenta_mudou = Signal()    # ligou ou desligou mover, girar, escalar ou medir
    menu_pedido = Signal(object)   # posição global do clique direito
    face_escolhida = Signal(object, object)   # peça, normal da face clicada (ferramenta "Face na mesa")

    def __init__(self, cena, parent=None):
        super().__init__(parent)
        self.cena = cena
        self.cor = QColor("#4fc3f7")
        self.modo = 0  # 0 = sólido, 1 = malha, 2 = sólido com malha
        self.mostrar_mesa = True
        self.mesa = [225.0, 225.0, 265.0]
        self.manter_proporcao = True
        self.ferramenta = None   # None, "mover", "girar", "escala", "medir"
        self.yaw, self.pitch = self.VISTAS["iso"]
        self.dist = 450.0
        self.alvo = np.zeros(3)
        self._gpu = {}
        self._ultimo = None
        self._botao = None
        self._hover = None
        self._arr = None      # arrasto de controle em andamento
        self._prev = None     # prévia da peça selecionada durante o arrasto
        self._prev_extra = {}  # prévia das outras peças do grupo (Ctrl + clique)
        self._face = None      # faces destacadas pela ferramenta "Face na mesa"
        self._clique_vazio = False
        self._novo = None
        self._medidas = []
        self._sem_controles = False
        self._moveu = False
        self._inicio_clique = None
        self.pintor = None
        self._fbo_sombra = self._fbo_contorno = None
        self._chave_sombra = None
        self._quadros = []            # hora dos últimos desenhos (medidor)
        self._anim = QVariantAnimation(self)      # a câmera desliza de uma vista para outra
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(320)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.valueChanged.connect(self._passo_camera)
        self._de = self._para = None
        self._giro = QTimer(self)     # giro automático
        self._giro.setInterval(16)
        self._giro.timeout.connect(self._passo_giro)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumSize(400, 300)
        self._montar_sobreposicoes()
        self.enquadrar()

    @property
    def sel(self):
        return self.cena.selecionada

    # ---- botões por cima do 3D ----
    NOMES_FERRAMENTAS = {"mover": "Mover", "girar": "Rotacionar", "escala": "Escalar", "medir": "Medir distância",
                         "face": "Face na mesa: clique numa face da peça"}

    def _montar_sobreposicoes(self):
        self.dica = QLabel(T("Arraste um modelo 3D para cá\n(.stl  .3mf  .obj  .ply  .zip)\nou use  “Abrir…”"), self)
        self.dica.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.dica.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.dica.setObjectName("dica3d")

        self.pilula = QLabel(self)
        self.pilula.setObjectName("pilula")
        self.pilula.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.pilula.hide()

        self.barra_vistas = QFrame(self)
        self.barra_vistas.setObjectName("barra3d")
        lay = QHBoxLayout(self.barra_vistas)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        for texto, nome, dica in (("Iso", "iso", "Vista isométrica"), ("Frente", "frente", "Vista frontal"),
                                  ("Topo", "topo", "Vista superior"), ("Lado", "lado", "Vista lateral"),
                                  ("Trás", "tras", "Vista traseira")):
            b = QToolButton()
            b.setText(T(texto))
            b.setToolTip(T(dica))
            b.clicked.connect(lambda _=False, n=nome: self.vista(n))
            lay.addWidget(b)
        b = QToolButton()
        b.setText("⛶")
        b.setToolTip(T("Ajustar à tela (F ou duplo clique)"))
        b.clicked.connect(lambda _=False: self.enquadrar(True))
        lay.addWidget(b)
        self.b_giro = QToolButton()
        self.b_giro.setText("⟳")
        self.b_giro.setCheckable(True)
        self.b_giro.setToolTip(T("Girar sozinho (clique na mesa para parar)"))
        self.b_giro.toggled.connect(self._ligar_giro)
        lay.addWidget(self.b_giro)

        self.lb_medidor = QLabel(self)
        self.lb_medidor.setObjectName("medidor")
        self.lb_medidor.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.lb_medidor.hide()
        self._t_medidor = QTimer(self)
        self._t_medidor.setInterval(300)
        self._t_medidor.timeout.connect(self._atualizar_medidor)

        self.lb_arrasto = QLabel(self)
        self.lb_arrasto.setObjectName("bolha")
        self.lb_arrasto.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.lb_arrasto.hide()

        self.lb_medida = QLabel(self)
        self.lb_medida.setObjectName("bolha")
        self.lb_medida.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.lb_medida.hide()

        # aviso "este modelo tem N partes soltas · Separar"
        self.aviso_partes = QFrame(self)
        self.aviso_partes.setObjectName("barra3d")
        lay = QHBoxLayout(self.aviso_partes)
        lay.setContentsMargins(14, 6, 6, 6)
        lay.setSpacing(8)
        ic = rotulo_icone("separar", 18)
        lay.addWidget(ic)
        self.lb_aviso_partes = QLabel("")
        lay.addWidget(self.lb_aviso_partes)
        self.b_aviso_separar = QPushButton(T("Separar"))
        self.b_aviso_separar.setObjectName("principal")
        self.b_aviso_separar.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.b_aviso_separar)
        b = QToolButton()
        b.setText("✕")
        b.setToolTip(T("Fechar"))
        b.clicked.connect(self.aviso_partes.hide)
        lay.addWidget(b)
        self.aviso_partes.hide()
        self._atualizar_barras()

    def mostrar_medidor(self, sim):
        self.lb_medidor.setVisible(sim)
        (self._t_medidor.start if sim else self._t_medidor.stop)()
        self._atualizar_medidor()

    def _atualizar_medidor(self):
        if not self.lb_medidor.isVisibleTo(self):
            return
        tri = sum(len(m.original) for m in self.cena.pecas if not m.oculto)
        agora = time.perf_counter()
        q = [t for t in self._quadros if agora - t < 1.0]
        fps = (len(q) - 1) / (q[-1] - q[0]) if len(q) > 4 and agora - q[-1] < 0.35 else None
        self.lb_medidor.setText(T("{n} triângulos", n=num(tri, 0)) + "   ·   " +
                                (f"{fps:.0f} FPS" if fps else T("parado")))
        self.lb_medidor.adjustSize()
        self.lb_medidor.move(12, self.height() - self.lb_medidor.height() - 12)

    def mostrar_aviso_partes(self, texto):
        self.lb_aviso_partes.setText(texto)
        self.aviso_partes.adjustSize()
        self._posicionar_aviso()
        self.aviso_partes.show()
        self.aviso_partes.raise_()

    def _posicionar_aviso(self):
        a = self.aviso_partes
        a.move((self.width() - a.width()) // 2, self.height() - a.height() - 58)

    def _atualizar_barras(self):
        if self.ferramenta:
            self.pilula.setText(T("{ferramenta}   ·   Esc para sair", ferramenta=T(self.NOMES_FERRAMENTAS[self.ferramenta])))
            self.pilula.adjustSize()
            self.pilula.move(12, getattr(self, "y_pilula", 12))   # abaixo da barra de ferramentas
            self.pilula.show()
        else:
            self.pilula.hide()
        self.ferramenta_mudou.emit()

    def _posicionar_medida(self):
        self.lb_medida.adjustSize()
        self.lb_medida.move((self.width() - self.lb_medida.width()) // 2,
                            self.height() - self.lb_medida.height() - 14)

    def _atualizar_medida(self):
        if self.ferramenta != "medir":
            self.lb_medida.hide()
            return
        if len(self._medidas) == 2:
            a, b = self._medidas
            d = b - a
            self.lb_medida.setText(T("Distância: {d} mm     ΔX {x}  ·  ΔY {y}  ·  ΔZ {z} mm",
                                     d=num(float(np.linalg.norm(d)), 2), x=num(abs(d[0]), 2),
                                     y=num(abs(d[1]), 2), z=num(abs(d[2]), 2)))
        elif len(self._medidas) == 1:
            self.lb_medida.setText(T("Selecione o segundo ponto"))
        else:
            self.lb_medida.setText(T("Selecione o primeiro ponto no objeto"))
        self._posicionar_medida()
        self.lb_medida.show()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.dica.setGeometry(self.rect())
        self.barra_vistas.adjustSize()
        x = self.width() - self.barra_vistas.width() - 12
        aperta = x < getattr(self, "fim_ferramentas", 0) + 12     # não cabem lado a lado: a das vistas desce
        self.barra_vistas.move(x, getattr(self, "y_pilula", 12) if aperta else 12)
        self._posicionar_medida()
        self._posicionar_aviso()
        self._atualizar_medidor()

    def definir_ferramenta(self, k):
        if k in ("mover", "girar", "escala") and self.sel is None:
            k = None
        if not self.cena.pecas:
            k = None
        if k != "medir":
            self._medidas = []
        self._face = None
        self.ferramenta = k
        self._hover = None
        self._atualizar_barras()
        self._atualizar_medida()
        self.unsetCursor()
        self.update()

    def atualizar(self, enquadrar=False, manter_medidas=False):
        """Chamar depois de qualquer mudança nas peças."""
        self._prev = self._novo = self._arr = None
        self._prev_extra = {}
        self._face = None
        self.dica.setVisible(not self.cena.pecas)
        if not manter_medidas:
            self._medidas = []
        if (self.ferramenta in ("mover", "girar", "escala") and self.sel is None) or not self.cena.pecas:
            self.ferramenta = None
        self._atualizar_barras()
        self._atualizar_medida()
        if enquadrar:
            self.enquadrar()
        self.update()

    def _caixa(self, m=None):
        m = self.sel if m is None else m
        if m is self.sel and self._prev is not None:
            return self._prev["mn"], self._prev["mx"]
        p = self._prev_extra.get(id(m))
        if p is not None:
            return p["mn"], p["mx"]
        return m.mn, m.mx

    def _caixa_grupo(self):
        """Caixa em volta de todas as peças selecionadas (os controles ficam no centro dela)."""
        caixas = [self._caixa(m) for m in self.cena.grupo()]
        return np.min([c[0] for c in caixas], axis=0), np.max([c[1] for c in caixas], axis=0)

    def fora_da_mesa(self, mn, mx):
        w, d, h = self.mesa
        tol = 0.01
        return bool(mn[0] < -w / 2 - tol or mx[0] > w / 2 + tol or mn[1] < -d / 2 - tol
                    or mx[1] > d / 2 + tol or mx[2] > h + tol)

    def capturar(self):
        """Imagem do 3D sem os controles (para salvar em PNG)."""
        self._sem_controles = True
        try:
            img = self.grabFramebuffer()
        finally:
            self._sem_controles = False
            self.update()
        return img

    # ---- câmera ----
    def _olho(self):
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        return self.alvo + self.dist * np.array([math.cos(p) * math.cos(y),
                                                 math.cos(p) * math.sin(y),
                                                 math.sin(p)])

    def _matrizes(self):
        aspecto = max(self.width(), 1) / max(self.height(), 1)
        perto = max(self.dist * 0.01, 0.05)
        longe = self.dist * 20 + max(self.mesa) * 4
        proj = matriz_perspectiva(self.FOV, aspecto, perto, longe)
        vis = matriz_olhar(self._olho(), self.alvo, np.array([0.0, 0.0, 1.0]))
        return proj, vis

    def _mvp(self):
        proj, vis = self._matrizes()
        return proj @ vis

    def _tela(self, p, mvp):
        c = mvp @ np.append(p, 1.0)
        if c[3] <= 1e-9:
            return None
        n = c[:3] / c[3]
        return np.array([(n[0] + 1) / 2 * self.width(), (1 - n[1]) / 2 * self.height()])

    def _raio_mouse(self, m, mvp):
        inv = np.linalg.inv(mvp)
        x = 2 * m[0] / max(self.width(), 1) - 1
        y = 1 - 2 * m[1] / max(self.height(), 1)
        a = inv @ np.array([x, y, -1.0, 1.0])
        b = inv @ np.array([x, y, 1.0, 1.0])
        a, b = a[:3] / a[3], b[:3] / b[3]
        return a, _normalizar(b - a)

    def _ponto_no_plano(self, m, mvp, z):
        o, d = self._raio_mouse(m, mvp)
        if abs(d[2]) < 1e-6:
            return None
        t = (z - o[2]) / d[2]
        return None if t <= 0 else o + d * t

    def _tocar(self, m, com_indice=False):
        """Qual peça está embaixo do mouse, e em que ponto (e qual triângulo, se com_indice)."""
        o, d = self._raio_mouse(m, self._mvp())
        melhor = None
        for peca in self.cena.pecas:
            if getattr(peca, "oculto", False):
                continue
            r = peca.tocar(o, d)
            if r is not None and (melhor is None or r[0] < melhor[0]):
                melhor = (r[0], peca, r[1])
        if melhor is None:
            return None
        if com_indice:
            return melhor[1], o + d * melhor[0], melhor[2]
        return melhor[1], o + d * melhor[0]

    def _faces_planas(self, peca, k):
        """Triângulos da mesma face plana do triângulo k (mesma direção e mesmo plano)."""
        g = getattr(self, "_face_guardada", None)
        if g is not None and g[0] is peca and g[1] == peca.versao and k in g[2]:
            return g[3]
        n = peca.normais[k]
        p0 = peca.atual[k, 0]
        mesma = (peca.normais @ n > 0.9995) & (np.abs((peca.atual[:, 0] - p0) @ n) < 0.05)
        idx = np.flatnonzero(mesma)
        if len(idx) > 60000:
            idx = np.array([k])
        r = (peca.atual[idx], n.copy())
        self._face_guardada = (peca, peca.versao, set(idx.tolist()), r)
        return r

    def enquadrar(self, animado=False):
        mn, mx = self.cena.limites()
        if mn is not None:
            alvo = (mn + mx) / 2
            raio = max(float(np.linalg.norm(mx - mn)) / 2, 1.0)
        else:
            alvo = np.zeros(3)
            raio = float(np.linalg.norm(self.mesa[:2])) / 2
        aspecto = max(self.width(), 1) / max(self.height(), 1)
        dist = raio / math.sin(math.radians(self.FOV / 2)) * 1.15
        if aspecto < 1:
            dist /= aspecto
        self._ir_camera(self.yaw, self.pitch, alvo, dist, animado)

    def vista(self, nome):
        yaw, pitch = self.VISTAS[nome]
        self.b_giro.setChecked(False)
        antes = self.yaw, self.pitch, self.alvo, self.dist
        self.yaw, self.pitch = yaw, pitch
        self.enquadrar()                       # calcula onde a câmera vai parar...
        fim = self.yaw, self.pitch, self.alvo, self.dist
        self.yaw, self.pitch, self.alvo, self.dist = antes
        self._ir_camera(*fim, True)            # ...e desliza até lá

    def _ir_camera(self, yaw, pitch, alvo, dist, animado):
        self._anim.stop()
        if not animado or not self.isVisible():
            self.yaw, self.pitch, self.alvo, self.dist = yaw, pitch, alvo, dist
            self.update()
            return
        self.yaw = yaw + (self.yaw - yaw + 180) % 360 - 180     # pelo caminho mais curto
        self._de = (self.yaw, self.pitch, self.alvo.copy(), self.dist)
        self._para = (yaw, pitch, alvo, dist)
        self._anim.start()

    def _passo_camera(self, t):
        if self._de is None:
            return
        self.yaw, self.pitch, self.alvo = (a + (b - a) * t for a, b in zip(self._de[:3], self._para[:3]))
        self.dist = self._de[3] * (self._para[3] / self._de[3]) ** t
        self.update()

    def _ligar_giro(self, sim):
        self._anim.stop()
        (self._giro.start if sim else self._giro.stop)()
        self._t_giro = time.perf_counter()

    def _passo_giro(self):
        agora = time.perf_counter()
        dt, self._t_giro = min(0.1, agora - self._t_giro), agora
        if self.isVisible():
            self.yaw += 28.0 * dt
            self.update()

    # ---- OpenGL ----
    def initializeGL(self):
        self._gpu = {}                # contexto novo: buffers antigos não valem mais
        self._fbo_sombra = self._fbo_contorno = self._chave_sombra = None
        self.pintor = Pintor()
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_MULTISAMPLE)
        gl.glEnable(gl.GL_NORMALIZE)
        gl.glShadeModel(gl.GL_SMOOTH)
        gl.glEnable(gl.GL_LIGHT0)
        gl.glEnable(gl.GL_LIGHT1)
        gl.glLightfv(gl.GL_LIGHT0, gl.GL_DIFFUSE, (0.75, 0.75, 0.75, 1.0))
        gl.glLightfv(gl.GL_LIGHT0, gl.GL_SPECULAR, (0.35, 0.35, 0.35, 1.0))
        gl.glLightfv(gl.GL_LIGHT1, gl.GL_DIFFUSE, (0.30, 0.30, 0.32, 1.0))
        gl.glLightfv(gl.GL_LIGHT1, gl.GL_SPECULAR, (0.0, 0.0, 0.0, 1.0))
        gl.glLightModelfv(gl.GL_LIGHT_MODEL_AMBIENT, (0.22, 0.22, 0.24, 1.0))
        gl.glLightModeli(gl.GL_LIGHT_MODEL_TWO_SIDE, gl.GL_TRUE)
        gl.glEnable(gl.GL_COLOR_MATERIAL)
        gl.glColorMaterial(gl.GL_FRONT_AND_BACK, gl.GL_AMBIENT_AND_DIFFUSE)
        gl.glMaterialfv(gl.GL_FRONT_AND_BACK, gl.GL_SPECULAR, (0.4, 0.4, 0.4, 1.0))
        gl.glMaterialf(gl.GL_FRONT_AND_BACK, gl.GL_SHININESS, 40.0)
        gl.glEnable(gl.GL_LINE_SMOOTH)

    def _sincronizar_gpu(self):
        """Manda para a placa de vídeo as peças novas ou alteradas, e apaga as que saíram."""
        vivas = {id(m): m for m in self.cena.pecas}
        for chave in list(self._gpu):
            e = self._gpu[chave]
            if chave not in vivas or vivas[chave] is not e[0]:
                try:
                    gl.glDeleteBuffers(2, e[2])
                except Exception:
                    pass
                del self._gpu[chave]
        for m in self.cena.pecas:
            e = self._gpu.get(id(m))
            suave = m.suaves is not None
            if e is not None and e[1] == suave:    # mover, girar e escalar não mexem nos dados da placa
                continue
            if e is not None:
                try:
                    gl.glDeleteBuffers(2, e[2])
                except Exception:
                    pass
            v, n = m.para_gpu()
            self._gpu[id(m)] = [m, suave, criar_vbo(v, n), len(v)]

    def _matriz_peca(self, m):
        if m is self.sel and self._prev is not None:
            return self._prev["G"]
        if id(m) in self._prev_extra:
            return self._prev_extra[id(m)]["G"]
        return m.matriz()

    def _visiveis(self):
        return [m for m in self.cena.pecas if not m.oculto and self._gpu.get(id(m), (0, 0, 0, 0))[3]]

    # ---- sombra na mesa ----
    TAM_SOMBRA = 384

    def _preparar_sombra(self):
        """Vê as peças de baixo para cima e borra: vira a sombra em volta do que encosta na mesa."""
        pecas = [m for m in self._visiveis()]
        if not pecas:
            self._chave_sombra = None
            return
        chave = tuple((id(m), self._matriz_peca(m).tobytes()) for m in pecas)
        if self._chave_sombra is not None and self._chave_sombra[0] == chave:
            return
        caixas = [self._caixa(m) for m in pecas]
        mn, mx = np.min([c[0] for c in caixas], 0), np.max([c[1] for c in caixas], 0)
        maior = float(max(mx[0] - mn[0], mx[1] - mn[1], 1.0))
        menor = min(float(max(c[1][0] - c[0][0], c[1][1] - c[0][1])) for c in caixas)
        espalha = float(np.clip(menor * 0.12, 1.5, 14.0))          # largura do borrão, em mm
        lado = maior / 2 + espalha * 3
        cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
        if self._fbo_sombra is None:
            self._fbo_sombra = [QOpenGLFramebufferObject(self.TAM_SOMBRA, self.TAM_SOMBRA) for _ in range(2)]
            for f in self._fbo_sombra:
                gl.glBindTexture(gl.GL_TEXTURE_2D, f.texture())
                for k, v in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR),
                             (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
                    gl.glTexParameteri(gl.GL_TEXTURE_2D, k, v)
        a, b = self._fbo_sombra
        gl.glViewport(0, 0, self.TAM_SOMBRA, self.TAM_SOMBRA)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_MULTISAMPLE)
        gl.glClearColor(0, 0, 0, 0)
        a.bind()
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        gl.glMatrixMode(gl.GL_PROJECTION)
        gl.glLoadIdentity()
        gl.glOrtho(-lado, lado, -lado, lado, -1e5, 1e5)
        gl.glMatrixMode(gl.GL_MODELVIEW)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendEquation(gl.GL_MAX)
        gl.glUseProgram(self.pintor.sombra)
        self.pintor.valor(self.pintor.sombra, "alcance", espalha * 1.6)
        for m in pecas:
            G = self._matriz_peca(m)
            V = np.diag([1.0, 1.0, -1.0, 1.0])
            V[0, 3], V[1, 3] = -cx, -cy
            gl.glLoadMatrixf(np.ascontiguousarray((V @ G).T, dtype=np.float32))
            triangulos_vbo(self._gpu[id(m)][2], self._gpu[id(m)][3])
        gl.glBlendEquation(gl.GL_FUNC_ADD)
        gl.glDisable(gl.GL_BLEND)
        gl.glUseProgram(self.pintor.borrar)
        gl.glUniform1i(gl.glGetUniformLocation(self.pintor.borrar, "tex"), 0)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        p = espalha / (2 * lado) / 4.0
        for alvo, fonte, passo in ((b, a, (p, 0)), (a, b, (0, p))):
            alvo.bind()
            gl.glBindTexture(gl.GL_TEXTURE_2D, fonte.texture())
            self.pintor.valor(self.pintor.borrar, "passo", *passo)
            self.pintor.tela_cheia()
        gl.glUseProgram(0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_MULTISAMPLE)
        self._voltar_tela()
        self._chave_sombra = (chave, cx, cy, lado)

    def _voltar_tela(self):
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._tela_atual)
        gl.glViewport(*self._viewport)

    def _desenhar_sombra(self):
        if self._chave_sombra is None:
            return
        _, cx, cy, lado = self._chave_sombra
        w, d = self.mesa[0] / 2, self.mesa[1] / 2
        x0, x1, y0, y1 = max(-w, cx - lado), min(w, cx + lado), max(-d, cy - lado), min(d, cy + lado)
        if x1 <= x0 or y1 <= y0:
            return
        gl.glColorMask(True, True, True, False)     # a janela em si não fica transparente
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_ZERO, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glEnable(gl.GL_TEXTURE_2D)
        gl.glTexEnvi(gl.GL_TEXTURE_ENV, gl.GL_TEXTURE_ENV_MODE, gl.GL_MODULATE)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._fbo_sombra[0].texture())
        gl.glColor4f(1, 1, 1, 0.45 if Tema.claro else 0.72)
        gl.glEnable(gl.GL_CULL_FACE)
        gl.glDepthMask(gl.GL_FALSE)
        gl.glBegin(gl.GL_QUADS)
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            gl.glTexCoord2f((x - cx) / (2 * lado) + 0.5, (y - cy) / (2 * lado) + 0.5)
            gl.glVertex3f(x, y, -0.05)
        gl.glEnd()
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glDisable(gl.GL_TEXTURE_2D)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        gl.glDisable(gl.GL_BLEND)
        gl.glColorMask(True, True, True, True)

    # ---- contorno da peça selecionada ----
    def _desenhar_contorno(self, proj, vis):
        grupo = [m for m in self.cena.grupo() if not m.oculto and id(m) in self._gpu]
        if not grupo:
            return
        _, _, w, h = self._viewport
        if self._fbo_contorno is None or self._fbo_contorno.width() != w or self._fbo_contorno.height() != h:
            f = QOpenGLFramebufferObjectFormat()
            f.setAttachment(QOpenGLFramebufferObject.Attachment.Depth)
            self._fbo_contorno = QOpenGLFramebufferObject(w, h, f)
        self._fbo_contorno.bind()
        gl.glViewport(0, 0, w, h)
        gl.glDisable(gl.GL_MULTISAMPLE)
        gl.glDisable(gl.GL_LIGHTING)
        gl.glClearColor(0, 0, 0, 0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        for i, m in enumerate(grupo):
            gl.glPushMatrix()
            gl.glMultMatrixf(np.ascontiguousarray(self._matriz_peca(m).T, dtype=np.float32))
            gl.glColor3f(0.2 + 0.8 * ((i * 37) % 97) / 97, 0, 0)
            triangulos_vbo(self._gpu[id(m)][2], self._gpu[id(m)][3])
            gl.glPopMatrix()
        gl.glEnable(gl.GL_MULTISAMPLE)
        self._voltar_tela()
        gl.glColorMask(True, True, True, False)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        prog = self.pintor.contorno
        gl.glUseProgram(prog)
        gl.glUniform1i(gl.glGetUniformLocation(prog, "tex"), 0)
        esp = 1.25 * self.devicePixelRatioF()
        self.pintor.valor(prog, "px", esp / w, esp / h)
        self.pintor.valor(prog, "cor", *((0.95, 0.52, 0.0) if Tema.claro else COR_HOVER))
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._fbo_contorno.texture())
        self.pintor.tela_cheia()
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        gl.glUseProgram(0)
        gl.glDisable(gl.GL_BLEND)
        gl.glColorMask(True, True, True, True)
        gl.glEnable(gl.GL_DEPTH_TEST)

    def paintGL(self):
        self._sincronizar_gpu()
        self._quadros = self._quadros[-90:] + [time.perf_counter()]
        self._tela_atual = int(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        self._viewport = [int(x) for x in gl.glGetIntegerv(gl.GL_VIEWPORT)]
        gl.glColorMask(True, True, True, True)
        gl.glDepthMask(True)
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glDisable(gl.GL_BLEND)          # o Qt usa a mesma placa e pode deixar isto ligado
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ZERO)
        sombra = False
        if self.pintor.ok and self.mostrar_mesa and self.modo != 1:
            try:
                self._preparar_sombra()
                sombra = True
            except Exception as ex:
                _registrar_erro(f"sombra da mesa: {ex!r}")
                self.pintor.ok = False
                gl.glUseProgram(0)
                self._voltar_tela()
        gl.glClearColor(0.12, 0.13, 0.15, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        self._desenhar_fundo()

        proj, vis = self._matrizes()
        gl.glMatrixMode(gl.GL_PROJECTION)
        gl.glLoadMatrixf(np.ascontiguousarray(proj.T, dtype=np.float32))
        gl.glMatrixMode(gl.GL_MODELVIEW)
        gl.glLoadIdentity()
        # luzes presas na câmera (sempre iluminando de frente)
        gl.glLightfv(gl.GL_LIGHT0, gl.GL_POSITION, (-0.4, 0.6, 1.0, 0.0))
        gl.glLightfv(gl.GL_LIGHT1, gl.GL_POSITION, (0.6, -0.4, 0.5, 0.0))
        gl.glLoadMatrixf(np.ascontiguousarray(vis.T, dtype=np.float32))

        self._vis = vis
        if self.mostrar_mesa:
            self._desenhar_mesa()
            if sombra:
                self._desenhar_sombra()
        for m in self.cena.pecas:
            if not getattr(m, "oculto", False):
                self._desenhar_peca(m)
        if not self._sem_controles:
            if self.pintor.ok and len(self.cena.pecas) > 1:
                self._desenhar_contorno(proj, vis)
            self._desenhar_selecao()
            self._desenhar_medidas()
            self._desenhar_controles()

    def _desenhar_fundo(self):
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_LIGHTING)
        gl.glMatrixMode(gl.GL_PROJECTION)
        gl.glLoadIdentity()
        gl.glMatrixMode(gl.GL_MODELVIEW)
        gl.glLoadIdentity()
        gl.glBegin(gl.GL_QUADS)
        gl.glColor3f(*Tema.gl("ceu"))
        gl.glVertex2f(-1, 1)
        gl.glVertex2f(1, 1)
        gl.glColor3f(*Tema.gl("chao"))
        gl.glVertex2f(1, -1)
        gl.glVertex2f(-1, -1)
        gl.glEnd()
        gl.glEnable(gl.GL_DEPTH_TEST)

    def _desenhar_mesa(self):
        w, d = self.mesa[0], self.mesa[1]
        x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2
        gl.glDisable(gl.GL_LIGHTING)

        # placa (só aparece vista de cima)
        gl.glEnable(gl.GL_CULL_FACE)
        gl.glColor3f(*Tema.gl("mesa"))
        gl.glBegin(gl.GL_QUADS)
        gl.glVertex3f(x0, y0, -0.3)
        gl.glVertex3f(x1, y0, -0.3)
        gl.glVertex3f(x1, y1, -0.3)
        gl.glVertex3f(x0, y1, -0.3)
        gl.glEnd()
        gl.glDisable(gl.GL_CULL_FACE)

        # grade de 10 em 10 mm (mais clara a cada 50 mm), partindo do centro
        gl.glLineWidth(1.0)
        gl.glBegin(gl.GL_LINES)
        z = -0.15
        for eixo_x in (True, False):
            limite = w / 2 if eixo_x else d / 2
            k = 0
            while k * 10 <= limite + 1e-6:
                for pos in {k * 10, -k * 10}:
                    if k % 5 == 0:
                        gl.glColor3f(*Tema.gl("linha_forte"))
                    else:
                        gl.glColor3f(*Tema.gl("linha"))
                    if eixo_x:
                        gl.glVertex3f(pos, y0, z)
                        gl.glVertex3f(pos, y1, z)
                    else:
                        gl.glVertex3f(x0, pos, z)
                        gl.glVertex3f(x1, pos, z)
                k += 1
        gl.glEnd()

        # borda da mesa
        gl.glLineWidth(2.0)
        gl.glColor3f(0.0, 0.68, 0.61)
        gl.glBegin(gl.GL_LINE_LOOP)
        gl.glVertex3f(x0, y0, z)
        gl.glVertex3f(x1, y0, z)
        gl.glVertex3f(x1, y1, z)
        gl.glVertex3f(x0, y1, z)
        gl.glEnd()

        # eixos no canto: X vermelho, Y verde, Z azul
        tam = max(min(w, d) * 0.12, 10)
        gl.glLineWidth(3.0)
        gl.glBegin(gl.GL_LINES)
        for i, fim in enumerate(((x0 + tam, y0, 0.2), (x0, y0 + tam, 0.2), (x0, y0, tam))):
            gl.glColor3f(*CORES_EIXOS[i])
            gl.glVertex3f(x0, y0, 0.2)
            gl.glVertex3f(*fim)
        gl.glEnd()
        gl.glLineWidth(1.0)

    def _desenhar_peca(self, m):
        e = self._gpu.get(id(m))
        if e is None or e[3] == 0:
            return
        vbo, qtd = e[2], e[3]
        r, g, b, _ = self.cor.getRgbF()
        if len(self.cena.pecas) > 1 and not any(m is q for q in self.cena.grupo()) and not self._sem_controles:
            r, g, b = r * 0.72, g * 0.72, b * 0.72    # as não selecionadas ficam um pouco mais escuras
        mn, mx = self._caixa(m)
        if self.mostrar_mesa and self.fora_da_mesa(mn, mx):
            # fora da mesa: deixa avermelhado, como nos fatiadores
            r, g, b = r * 0.45 + 0.55, g * 0.45 + 0.12, b * 0.45 + 0.12

        gl.glPushMatrix()
        gl.glMultMatrixf(np.ascontiguousarray(self._matriz_peca(m).T, dtype=np.float32))
        if self.modo in (0, 2):  # sólido
            gl.glPolygonMode(gl.GL_FRONT_AND_BACK, gl.GL_FILL)
            if self.modo == 2:
                gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
                gl.glPolygonOffset(1.0, 1.0)
            if self.pintor.ok:
                self.pintor.usar_peca((r, g, b), self._vis)
            else:
                gl.glEnable(gl.GL_LIGHTING)
                gl.glColor3f(r, g, b)
            triangulos_vbo(vbo, qtd)
            if self.pintor.ok:
                gl.glUseProgram(0)
            gl.glDisable(gl.GL_POLYGON_OFFSET_FILL)

        if self.modo in (1, 2):  # malha
            gl.glDisable(gl.GL_LIGHTING)
            gl.glPolygonMode(gl.GL_FRONT_AND_BACK, gl.GL_LINE)
            gl.glLineWidth(1.0)
            if self.modo == 1:
                gl.glColor3f(r, g, b)
            else:
                gl.glColor3f(r * 0.45, g * 0.45, b * 0.45)
            triangulos_vbo(vbo, qtd)
            gl.glPolygonMode(gl.GL_FRONT_AND_BACK, gl.GL_FILL)
        gl.glDisable(gl.GL_LIGHTING)
        gl.glPopMatrix()

    @staticmethod
    def _linhas_caixa(mn, mx):
        cantos = [np.array([x, y, z]) for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])]
        gl.glBegin(gl.GL_LINES)
        for i in range(8):
            for j in range(i + 1, 8):
                if bin(i ^ j).count("1") == 1:
                    gl.glVertex3f(*cantos[i])
                    gl.glVertex3f(*cantos[j])
        gl.glEnd()

    def _desenhar_selecao(self):
        if self._face is not None:   # face destacada pela ferramenta "Face na mesa"
            gl.glDisable(gl.GL_LIGHTING)
            gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
            gl.glPolygonOffset(-1.0, -1.0)
            gl.glColor3f(*COR_HOVER)
            pontos = np.ascontiguousarray(self._face[0].reshape(-1, 3), dtype=np.float32)
            gl.glEnableClientState(gl.GL_VERTEX_ARRAY)
            gl.glVertexPointer(3, gl.GL_FLOAT, 0, pontos)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, len(pontos))
            gl.glDisableClientState(gl.GL_VERTEX_ARRAY)
            gl.glDisable(gl.GL_POLYGON_OFFSET_FILL)
        if self.pintor.ok or self.sel is None or len(self.cena.pecas) < 2 or self.ferramenta == "escala":
            return
        gl.glDisable(gl.GL_LIGHTING)
        gl.glColor3f(*COR_HOVER)
        gl.glLineWidth(1.5)
        for m in self.cena.grupo():
            mn, mx = self._caixa(m)
            self._linhas_caixa(mn, mx)
        gl.glLineWidth(1.0)

    def _desenhar_medidas(self):
        if self.ferramenta != "medir" or not self._medidas:
            return
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_LIGHTING)
        gl.glColor3f(*COR_HOVER)
        if len(self._medidas) == 2:
            gl.glLineWidth(3.0)
            gl.glBegin(gl.GL_LINES)
            gl.glVertex3f(*self._medidas[0])
            gl.glVertex3f(*self._medidas[1])
            gl.glEnd()
        gl.glPointSize(11.0)
        gl.glBegin(gl.GL_POINTS)
        for p in self._medidas:
            gl.glVertex3f(*p)
        gl.glEnd()
        gl.glPointSize(1.0)
        gl.glLineWidth(1.0)
        gl.glEnable(gl.GL_DEPTH_TEST)

    # ---- controles arrastáveis ----
    @staticmethod
    def _raio_controle(h):
        return max(float(np.linalg.norm(h)) * 1.05, 8.0)

    def _alcas(self):
        """Lista dos controles da peça selecionada: (tipo, id, pontos)."""
        if self.sel is None or self.ferramenta not in ("mover", "girar", "escala"):
            return []
        mn, mx = self._caixa_grupo()
        c, h = (mn + mx) / 2, (mx - mn) / 2
        R = self._raio_controle(h)
        E = np.identity(3)
        alcas = []
        if self.ferramenta == "mover":
            comp = max(h[0], h[1]) + R * 0.45
            for w in (0, 1):
                fim = c + E[w] * comp
                alcas.append(("seta", f"m{w}", (c, fim, fim + E[w] * comp * self.PONTA)))
            alcas.append(("ponto", "mxy", (c,)))
        elif self.ferramenta == "girar":
            ang = np.linspace(0, 2 * np.pi, 97)
            for w in range(3):
                u, v = [k for k in range(3) if k != w]
                pts = [c + R * 0.75 * (math.cos(a) * E[u] + math.sin(a) * E[v]) for a in ang]
                alcas.append(("anel", f"r{w}", pts))
        elif self.ferramenta == "escala":
            margem = R * 0.18
            for w in range(3):
                for sg, s in ((1, "+"), (-1, "-")):
                    alcas.append(("ponto", f"s{w}{s}", (c + E[w] * sg * (h[w] + margem),)))
            alcas.append(("ponto", "su", (mx + margem * 0.6,)))
        return alcas

    def _alca_sob_mouse(self, m):
        mvp = self._mvp()
        melhor, menor = None, 1e9
        for tipo, ident, pts in self._alcas():
            tela = [self._tela(p, mvp) for p in pts]
            if any(t is None for t in tela):
                continue
            if tipo == "ponto":
                d = float(np.linalg.norm(m - tela[0])) - 4   # pontos têm prioridade
                limite = 14
            elif tipo == "seta":
                # a seta inteira vale: a linha (até a ponta) e a cabeça, com folga maior na cabeça
                d_linha = _dist_ponto_segmento(m, tela[0], tela[2])
                d_cabeca = _dist_ponto_segmento(m, tela[1], tela[2]) - 5
                d = min(d_linha, d_cabeca)
                limite = 10
            else:
                d = min(_dist_ponto_segmento(m, tela[i], tela[i + 1]) for i in range(len(tela) - 1))
                limite = 9
            if d < limite and d < menor:
                melhor, menor = ident, d
        return melhor

    def _cor_alca(self, ident):
        if ident == self._hover or (self._arr is not None and self._arr["id"] == ident):
            return COR_HOVER
        if ident in ("mxy", "su"):
            return (0.92, 0.92, 0.92)
        return CORES_EIXOS[int(ident[1])]

    def _desenhar_controles(self):
        alcas = self._alcas()
        if not alcas:
            return
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_LIGHTING)
        mn, mx = self._caixa_grupo()
        c = (mn + mx) / 2
        for tipo, ident, pts in alcas:
            cor = self._cor_alca(ident)
            gl.glColor3f(*cor)
            if tipo == "seta":
                a, b, ponta = pts
                gl.glLineWidth(4.0 if cor == COR_HOVER else 3.0)
                gl.glBegin(gl.GL_LINES)
                gl.glVertex3f(*a)
                gl.glVertex3f(*b)
                gl.glEnd()
                self._cone(b, ponta, cor)
            elif tipo == "anel":
                gl.glLineWidth(4.0 if cor == COR_HOVER else 2.5)
                gl.glBegin(gl.GL_LINE_STRIP)
                for p in pts:
                    gl.glVertex3f(*p)
                gl.glEnd()
            else:
                if ident.startswith("s"):   # linha do centro até o quadradinho
                    gl.glLineWidth(1.5)
                    gl.glBegin(gl.GL_LINES)
                    gl.glVertex3f(*c)
                    gl.glVertex3f(*pts[0])
                    gl.glEnd()
                gl.glPointSize(15.0 if cor == COR_HOVER else 12.0)
                gl.glBegin(gl.GL_POINTS)
                gl.glVertex3f(*pts[0])
                gl.glEnd()
        if self.ferramenta == "escala":   # caixa em volta da peça
            gl.glColor3f(0.75, 0.75, 0.75)
            gl.glLineWidth(1.0)
            self._linhas_caixa(mn, mx)
        gl.glPointSize(1.0)
        gl.glLineWidth(1.0)
        gl.glEnable(gl.GL_DEPTH_TEST)

    @staticmethod
    def _cone(base, ponta, cor):
        eixo = ponta - base
        comp = float(np.linalg.norm(eixo))
        if comp < 1e-6:
            return
        d = eixo / comp
        aux = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u = _normalizar(np.cross(d, aux))
        v = np.cross(d, u)
        raio = comp * 0.30
        gl.glColor3f(*cor)
        gl.glBegin(gl.GL_TRIANGLE_FAN)
        gl.glVertex3f(*ponta)
        for k in range(17):
            t = 2 * math.pi * k / 16
            gl.glVertex3f(*(base + raio * (math.cos(t) * u + math.sin(t) * v)))
        gl.glEnd()

    def _quantidade_no_eixo(self, mvp, c, eixo, comp, m0, m):
        """Quanto o mouse andou (em mm) na direção de um eixo, olhando a tela."""
        p0, p1 = self._tela(c, mvp), self._tela(c + eixo * comp, mvp)
        if p0 is None or p1 is None:
            return 0.0
        a = p1 - p0
        la2 = float(np.dot(a, a))
        if la2 < 9:
            return 0.0
        return float(np.dot(m - m0, a)) / la2 * comp

    def _angulo_plano(self, m, mvp, c, w):
        """Ângulo (graus) do ponto do mouse no plano do anel do eixo w, ou None se o anel está de lado."""
        o, d = self._raio_mouse(m, mvp)
        if abs(d[w]) < 0.12:
            return None
        t = (c[w] - o[w]) / d[w]
        if t <= 0:
            return None
        p = o + d * t - c
        u, v = ((1, 2), (2, 0), (0, 1))[w]
        return math.degrees(math.atan2(p[v], p[u]))

    @staticmethod
    def _angulo_tela(m, pc):
        return math.degrees(math.atan2(-(m[1] - pc[1]), m[0] - pc[0]))

    def _iniciar_arrasto(self, ident, m, z_plano=None):
        mod = self.sel
        mvp = self._mvp()
        gmn, gmx = self._caixa_grupo()
        a = {"id": ident, "m0": m, "mvp": mvp, "olho": self._olho(), "R0": mod.R.copy(),
             "S0": mod.S.copy(), "pos0": mod.pos.copy(), "mn": gmn.copy(), "mx": gmx.copy(),
             "z": z_plano, "acum": 0.0, "ang_ult": None,
             # outras peças do grupo: (peça, R, S, pos, centro)
             "extras": [(q, q.R.copy(), q.S.copy(), q.pos.copy(), (q.mn + q.mx) / 2)
                        for q in self.cena.grupo()[1:]]}
        a["centro0"] = (mod.mn + mod.mx) / 2
        c = (mod.mn + mod.mx) / 2
        if ident == "mxy":
            a["z"] = c[2]
        if ident.startswith("r"):
            w = int(ident[1])
            ang = self._angulo_plano(m, mvp, c, w)
            a["no_plano"] = ang is not None
            if ang is None:
                pc = self._tela(c, mvp)
                ang = self._angulo_tela(m, pc) if pc is not None else 0.0
            a["ang_ult"] = ang
        self._arr = a

    def _arrastar(self, m, shift):
        a, mod = self._arr, self.sel
        ident, mvp = a["id"], a["mvp"]
        c = (a["mn"] + a["mx"]) / 2
        h = (a["mx"] - a["mn"]) / 2
        R = self._raio_controle(h)
        E = np.identity(3)
        R2, S2, pos2 = a["R0"], a["S0"].copy(), a["pos0"].copy()
        texto = ""
        giro = None                    # rotação aplicada (para levar o grupo junto)
        fator = None                   # escala nos eixos X, Y, Z da mesa

        if ident in ("m0", "m1"):
            w = int(ident[1])
            pos2[w] += self._quantidade_no_eixo(mvp, c, E[w], R, a["m0"], m)
        elif ident in ("mxy", "corpo"):
            p0 = self._ponto_no_plano(a["m0"], mvp, a["z"])
            p1 = self._ponto_no_plano(m, mvp, a["z"])
            if p0 is not None and p1 is not None:
                pos2 = pos2 + (p1 - p0)[:2]
        elif ident.startswith("r"):
            w = int(ident[1])
            if a["no_plano"]:
                # ângulo medido no plano do próprio anel (exato, mesmo em perspectiva)
                ang = self._angulo_plano(m, mvp, c, w)
                sinal = 1.0
            else:
                # anel visto de lado: usa o ângulo na tela
                pc = self._tela(c, mvp)
                ang = self._angulo_tela(m, pc) if pc is not None else None
                sinal = 1.0 if np.dot(E[w], a["olho"] - c) >= 0 else -1.0
            if ang is not None:
                passo = (ang - a["ang_ult"] + 180) % 360 - 180
                a["acum"] += passo
                a["ang_ult"] = ang
            graus = a["acum"] * sinal
            if not shift:
                graus = round(graus / 5) * 5     # de 5 em 5 graus (Shift = livre)
            giro = matriz_rotacao(w, graus)
            R2 = giro @ a["R0"]
            texto = f"{'XYZ'[w]}: {num(graus, 0)}°"
        elif ident == "su":
            pc = self._tela(c, mvp)
            if pc is not None:
                f = np.linalg.norm(m - pc) / max(np.linalg.norm(a["m0"] - pc), 1.0)
                S2 = a["S0"] * max(f, 0.001)
                fator = np.full(3, max(f, 0.001))
        elif ident.startswith("s"):
            w = int(ident[1])
            sg = 1.0 if ident[2] == "+" else -1.0
            andou = self._quantidade_no_eixo(mvp, c, E[w] * sg, R, a["m0"], m)
            hw = max(h[w], 1e-6)
            f = max(hw + andou, hw * 0.001) / hw
            if self.manter_proporcao:
                S2 = a["S0"] * f
                fator = np.full(3, f)
            else:
                S2[mod.eixo_local(w, a["R0"])] *= f
                fator = np.ones(3)
                fator[w] = f

        # grupo (Ctrl + clique): as outras peças andam, giram e crescem junto, em volta do centro do grupo
        self._prev_extra = {}
        extras_novos = []
        if a["extras"]:
            def levar(R0, S0, p0, centro):
                if giro is not None:
                    novo_c = c + giro @ (centro - c)
                    return giro @ R0, S0, p0 + (novo_c - centro)[:2]
                if fator is not None:
                    if np.allclose(fator, fator[0]):
                        S = S0 * fator[0]
                    else:   # só um eixo da mesa: estica o eixo da peça que está alinhado com ele
                        w_mesa = int(np.argmax(np.abs(fator - 1)))
                        S = S0.copy()
                        S[int(np.argmax(np.abs(R0[w_mesa, :])))] *= fator[w_mesa]
                    novo_c = c + fator * (centro - c)
                    return R0, S, p0 + (novo_c - centro)[:2]
                return R0, S0, p0 + (pos2 - a["pos0"])
            R2, S2, pos2 = levar(a["R0"], a["S0"], a["pos0"], a["centro0"]) if (giro is not None or fator is not None) \
                else (R2, S2, pos2)
            for q, R0, S0, p0, centro in a["extras"]:
                novo = levar(R0, S0, p0, centro)
                self._prev_extra[id(q)] = q.previa(*novo)
                extras_novos.append((q, novo))
        a["extras_novos"] = extras_novos

        self._prev = mod.previa(R2, S2, pos2)
        self._novo = (R2, S2, pos2)
        dim = self._prev["dim"]
        if not texto:
            if ident.startswith("m") or ident == "corpo":
                cx = (self._prev["mn"] + self._prev["mx"]) / 2
                texto = f"X {num(cx[0] + self.mesa[0] / 2)}   Y {num(cx[1] + self.mesa[1] / 2)}"
            else:
                texto = f"{num(dim[0])} × {num(dim[1])} × {num(dim[2])} mm"
        self.lb_arrasto.setText(texto)
        self.lb_arrasto.adjustSize()
        self.lb_arrasto.move(int(m[0]) + 18, int(m[1]) + 18)
        self.lb_arrasto.show()
        self.previa_mudou.emit(dim)
        self.update()

    def _terminar_arrasto(self):
        novo = self._novo
        if novo is not None and self.sel is not None:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                self.cena.registrar()
                self.sel.definir(*novo)
                for q, valores in (self._arr or {}).get("extras_novos", []):
                    q.definir(*valores)
            finally:
                QApplication.restoreOverrideCursor()
        self._arr = self._prev = self._novo = None
        self._prev_extra = {}
        self.lb_arrasto.hide()
        if novo is not None:
            self._medidas = []
            self._atualizar_medida()
            self.alterado.emit()
        self.update()

    # ---- mouse ----
    def mousePressEvent(self, e):
        p = e.position()
        m = np.array([p.x(), p.y()])
        self._ultimo = p
        self._inicio_clique = p
        self._moveu = False
        self._botao = e.button()
        self._anim.stop()
        self.b_giro.setChecked(False)
        if e.button() != Qt.MouseButton.LeftButton or not self.cena.pecas:
            return
        if self.ferramenta in ("mover", "girar", "escala") and self.sel is not None:
            alca = self._alca_sob_mouse(m)
            if alca:
                self._iniciar_arrasto(alca, m)
                return
        if self.ferramenta == "face":
            toque = self._tocar(m, com_indice=True)
            if toque is not None:
                peca, _, k = toque
                self._botao = None
                self.face_escolhida.emit(peca, self._faces_planas(peca, k)[1])
            return
        toque = self._tocar(m)
        self._clique_vazio = toque is None
        if self.ferramenta == "medir":
            if toque is not None:
                if len(self._medidas) >= 2:
                    self._medidas = []
                self._medidas.append(toque[1])
                self._atualizar_medida()
                self._botao = None
                self.update()
            return
        if toque is not None:
            peca, ponto = toque
            if e.modifiers() & Qt.KeyboardModifier.ControlModifier:   # Ctrl + clique: soma ou tira do grupo
                self.cena.selecionar(peca, somar=True)
                self._botao = None
                self.selecao_mudou.emit()
                self.update()
                return
            grupo = self.cena.grupo()
            if any(peca is q for q in grupo):
                if peca is not self.sel:   # clicou noutra peça do grupo: ela vira a principal
                    self.cena.selecionada = peca
                    self.cena.extras = [q for q in grupo if q is not peca]
                    self.selecao_mudou.emit()
                    self.update()
            elif peca is not self.sel or self.cena.extras:
                self.cena.selecionar(peca)
                self.selecao_mudou.emit()
                self.update()
            # botão esquerdo numa peça: arrastar move a peça (com qualquer ferramenta, ou nenhuma)
            self._iniciar_arrasto("corpo", m, z_plano=float(ponto[2]))

    def mouseReleaseEvent(self, e):
        if (e.button() == Qt.MouseButton.LeftButton and self._arr is None and self._clique_vazio
                and not self._moveu and self.cena.extras):
            self.cena.extras = []   # clique no vazio: desfaz o grupo
            self.selecao_mudou.emit()
            self.update()
        self._clique_vazio = False
        if self._arr is not None:
            self._terminar_arrasto()
            self.unsetCursor()
        elif e.button() == Qt.MouseButton.RightButton and not getattr(self, "_moveu", True):
            # clique direito sem arrastar: seleciona o que está embaixo e abre o menu
            p = e.position()
            toque = self._tocar(np.array([p.x(), p.y()])) if self.cena.pecas else None
            if toque is not None and not any(toque[0] is q for q in self.cena.grupo()):
                self.cena.selecionar(toque[0])
                self.selecao_mudou.emit()
                self.update()
            self._botao = None
            self.menu_pedido.emit(e.globalPosition().toPoint())
            return
        self._botao = None

    def mouseMoveEvent(self, e):
        p = e.position()
        m = np.array([p.x(), p.y()])
        if self._arr is not None:
            if self._arr["id"] == "corpo" and not self._moveu:
                ini = self._inicio_clique   # um clique sem arrastar só seleciona, não mexe
                if abs(p.x() - ini.x()) + abs(p.y() - ini.y()) < 5:
                    return
                self._moveu = True
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
            shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self._arrastar(m, shift)
            return
        if self._botao is None:   # só passando o mouse: destacar controle
            if self.ferramenta == "face":
                toque = self._tocar(m, com_indice=True)
                self._face = self._faces_planas(toque[0], toque[2]) if toque is not None else None
                self.setCursor(Qt.CursorShape.PointingHandCursor if toque is not None else Qt.CursorShape.ArrowCursor)
                self.update()
                return
            if self.ferramenta in ("mover", "girar", "escala"):
                alca = self._alca_sob_mouse(m)
                if alca != self._hover:
                    self._hover = alca
                    if alca:
                        self.setCursor(Qt.CursorShape.PointingHandCursor)
                    else:
                        self.unsetCursor()
                    self.update()
            return
        if self._ultimo is None:
            return
        if not self._moveu:
            ini = self._inicio_clique
            if abs(p.x() - ini.x()) + abs(p.y() - ini.y()) < 5:
                return
            self._moveu = True
        dx, dy = p.x() - self._ultimo.x(), p.y() - self._ultimo.y()
        self._ultimo = p
        deslocar = (self._botao == Qt.MouseButton.MiddleButton
                    or bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier))
        if not deslocar:   # esquerdo no vazio ou direito: girar a mesa
            self.yaw -= dx * 0.4
            self.pitch = max(-89.0, min(89.0, self.pitch + dy * 0.4))
        else:  # botão do meio (ou Shift + arrastar): deslocar a vista
            olho = self._olho()
            f = _normalizar(self.alvo - olho)
            s = _normalizar(np.cross(f, np.array([0.0, 0.0, 1.0])))
            u = np.cross(s, f)
            esc = 2 * self.dist * math.tan(math.radians(self.FOV / 2)) / max(self.height(), 1)
            self.alvo = self.alvo + (-dx * s + dy * u) * esc
        self.update()

    def wheelEvent(self, e):
        self._anim.stop()
        passos = e.angleDelta().y() / 120.0
        self.dist = max(1.0, min(self.dist * (0.85 ** passos), 100000.0))
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self._arr is None and self.ferramenta != "medir":
            self.enquadrar(True)


# ---------------------------------------------------------------------------
#  Biblioteca (pastas com miniaturas)
# ---------------------------------------------------------------------------
class Trabalhos(QObject):
    """Faz contas fora da janela (sem travar) e entrega o resultado de volta nela."""
    _pronto = Signal(object, object, object)

    def __init__(self, maximo=1):
        super().__init__()
        self.pool = QThreadPool()
        self.pool.setMaxThreadCount(maximo)
        self._pronto.connect(self._entregar)

    def fazer(self, funcao, ao_terminar, prioridade=0):
        """ao_terminar(resultado, erro) roda na janela."""
        def tarefa():
            try:
                r, erro = funcao(), None
            except Exception as ex:
                r, erro = None, ex
            try:
                self._pronto.emit(ao_terminar, r, erro)
            except RuntimeError:   # o programa já está fechando
                pass
        self.pool.start(tarefa, prioridade)

    def _entregar(self, ao_terminar, r, erro):
        ao_terminar(r, erro)


class ResumoPastas(QObject):
    """Conta os modelos das pastas em segundo plano e lembra o resultado."""
    pronto = Signal(str)

    def __init__(self):
        super().__init__()
        self.trabalhos = Trabalhos(2)
        self.dados = {}          # pasta -> (qtd, exemplos, bytes, subpastas, esconder)
        self._pedidos = {}       # pasta -> hora do último pedido

    def pedir(self, pasta):
        """O que já se sabe da pasta (ou None); se estiver velho, manda contar de novo."""
        agora = time.monotonic()
        if agora - self._pedidos.get(pasta, -1e9) > 2.0:
            self._pedidos[pasta] = agora

            def contar():
                r = resumo_da_pasta(pasta)
                return r + (r[0] == 0 and not _so_pastas_vazias(pasta),)
            self.trabalhos.fazer(contar, lambda r, erro: self._chegou(pasta, r))
        return self.dados.get(pasta)

    def _chegou(self, pasta, r):
        if r is not None and self.dados.get(pasta) != r:
            self.dados[pasta] = r
            self.pronto.emit(pasta)

    def esquecer(self):
        self._pedidos.clear()


class Miniaturas(QObject):
    """
    Faz e guarda as miniaturas; usado pela tela Biblioteca e pela aba Biblioteca.
    No disco elas ficam sem cor; a cor escolhida é aplicada na hora de mostrar.
    """
    pronta = Signal(str)            # a miniatura deste arquivo chegou (veja pixmap() e falhou())
    cor_mudou = Signal()
    cache_limpo = Signal()
    _feita = Signal(str, object, object, object)
    LIMITE_MEMORIA = 600            # miniaturas prontas na memória

    def __init__(self, cor_atual):
        super().__init__()
        self.cor_atual = cor_atual
        self.pool = QThreadPool()
        self.pool.setMaxThreadCount(max(1, min(3, (os.cpu_count() or 2) - 1)))
        self._feita.connect(self._chegou)
        self._pendentes = set()
        self._memoria = OrderedDict()    # caminho -> (assinatura, QPixmap ou None)
        self._infos = {}
        self._medidas = {}               # caminho -> (data, bytes)

    @staticmethod
    def _nome_cache(caminho, st, versao="v3"):
        chave = f"{caminho}|{st.st_mtime_ns}|{st.st_size}|{TAM_MINIATURA}|{versao}"
        return os.path.join(pasta_dados("miniaturas"), hashlib.sha1(chave.encode("utf-8", "ignore")).hexdigest() + ".png")

    def _nome_antigo(self, caminho, st):
        """Miniatura da versão 1.10 ou anterior (já colorida): dá para aproveitar."""
        chave = f"{caminho}|{st.st_mtime_ns}|{st.st_size}|{self.cor_atual().name()}|{TAM_MINIATURA}|v2"
        return os.path.join(pasta_dados("miniaturas"), hashlib.sha1(chave.encode("utf-8", "ignore")).hexdigest() + ".png")

    def _assinatura(self, st):
        return (st.st_mtime_ns, st.st_size, self.cor_atual().name())

    def levar_cache(self, antigo, novo, copiar=False):
        """Arquivo renomeado, movido ou copiado: a miniatura vai junto (não precisa gerar de novo)."""
        try:
            if os.path.isdir(novo):
                pares = [(os.path.join(antigo, os.path.relpath(c, novo)), c) for c in modelos_dentro(novo, 5000)]
            else:
                pares = [(antigo, novo)]
            for a, n in pares:
                try:
                    st = os.stat(n)
                except OSError:
                    continue
                de, para = self._nome_cache(a, st), self._nome_cache(n, st)
                for ext in (".png", ".json"):
                    o, d = os.path.splitext(de)[0] + ext, os.path.splitext(para)[0] + ext
                    if os.path.isfile(o) and not os.path.exists(d):
                        (shutil.copy2 if copiar else os.replace)(o, d)
        except Exception as ex:   # sem miniatura no cache ela só é gerada de novo
            _registrar_erro(f"levar cache {antigo} -> {novo}: {ex!r}")

    def pixmap(self, caminho):
        """A miniatura, se já estiver na memória (sem ir ao disco)."""
        e = self._memoria.get(caminho)
        if e is None:
            return None
        self._memoria.move_to_end(caminho)
        return e[1]

    def falhou(self, caminho):
        e = self._memoria.get(caminho)
        return e is not None and e[1] is None

    def pedir(self, caminho, prioridade=0):
        """True se a miniatura (ou a falha) já está na memória; senão busca em segundo plano e avisa por `pronta`."""
        try:
            st = os.stat(caminho)
        except OSError:
            self._memoria[caminho] = (None, None)
            return True
        assinatura = self._assinatura(st)
        self._medidas[caminho] = assinatura
        e = self._memoria.get(caminho)
        if e is not None and e[0] == assinatura:
            return True
        if caminho not in self._pendentes:
            self._pendentes.add(caminho)
            cor = tuple(self.cor_atual().getRgbF()[:3])
            destino, antigo = self._nome_cache(caminho, st), self._nome_antigo(caminho, st)
            self.pool.start(lambda: self._fazer(caminho, destino, antigo, cor, assinatura), prioridade)
        return False

    def _fazer(self, caminho, destino, antigo, cor, assinatura):
        """Em segundo plano: lê do disco, aproveita a antiga ou desenha; depois aplica a cor."""
        img = info = None
        try:
            base = os.path.splitext(destino)[0]
            cinza = self._ler_cinza(destino)
            if cinza is None and os.path.isfile(antigo):
                cinza = self._descolorir(antigo, cor)
                if cinza is not None:
                    self._gravar_cinza(cinza, destino)
                    velho = os.path.splitext(antigo)[0] + ".json"
                    if os.path.isfile(velho):
                        os.replace(velho, base + ".json")
                    os.remove(antigo)
            if cinza is None:
                tris = carregar_para_miniatura(caminho)
                cinza = miniatura(tris, TAM_MINIATURA)
                self._gravar_cinza(cinza, destino)
                pts = tris.reshape(-1, 3)
                with open(base + ".json", "w", encoding="utf-8") as f:
                    json.dump({"dim": [float(x) for x in (pts.max(0) - pts.min(0))], "tri": int(len(tris))}, f)
            try:
                with open(base + ".json", encoding="utf-8") as f:
                    info = json.load(f)
            except (OSError, ValueError):
                pass
            rgba = tingir(cinza, cor)
            h, w = rgba.shape[:2]
            img = QImage(rgba.data, w, h, 4 * w, QImage.Format.Format_RGBA8888).convertToFormat(
                QImage.Format.Format_ARGB32_Premultiplied)
        except Exception:
            img = None
        try:
            self._feita.emit(caminho, img, info, assinatura)
        except RuntimeError:
            pass

    @staticmethod
    def _ler_cinza(png):
        if not os.path.isfile(png):
            return None
        q = QImage(png)
        if q.isNull():
            return None
        q = q.convertToFormat(QImage.Format.Format_RGBA8888)
        a = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.bytesPerLine())[:, :4 * q.width()]
        return a.reshape(q.height(), q.width(), 4)[..., [0, 3]].copy()

    @staticmethod
    def _gravar_cinza(cinza, destino):
        rgba = np.dstack([cinza[..., 0]] * 3 + [cinza[..., 1]])
        rgba = np.ascontiguousarray(rgba)
        h, w = rgba.shape[:2]
        QImage(rgba.data, w, h, 4 * w, QImage.Format.Format_RGBA8888).copy().save(destino, "PNG")

    @staticmethod
    def _descolorir(png, cor):
        q = QImage(png)
        if q.isNull():
            return None
        q = q.convertToFormat(QImage.Format.Format_RGBA8888)
        a = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.width(), 4)
        k = int(np.argmin([c if c > 0.15 else 9 for c in cor]))   # canal que menos estoura na luz forte
        if cor[k] <= 0.15:
            return None
        luz = np.clip(a[..., k].astype(np.float32) / (cor[k] * BRILHO_MINIATURA), 0, 255)
        return np.dstack([luz.astype(np.uint8), a[..., 3]])

    def info(self, caminho):
        return self._infos.get(caminho)

    def medidas(self, caminho):
        """(data em ns, bytes) do arquivo, se a miniatura dele já passou por aqui."""
        e = self._memoria.get(caminho)
        return e[0] if e is not None and e[0] is not None else self._medidas.get(caminho)

    def recolorir(self):
        """A cor dos modelos mudou: as miniaturas voltam na cor nova."""
        self._memoria.clear()
        self.cor_mudou.emit()

    def parar(self):
        self.pool.clear()
        self._pendentes.clear()

    def tamanho_cache(self):
        """(quantidade de miniaturas, bytes ocupados)"""
        pasta = pasta_dados("miniaturas")
        qtd = total = 0
        try:
            for e in os.scandir(pasta):
                if e.is_file():
                    total += e.stat().st_size
                    qtd += e.name.endswith(".png")
        except OSError:
            pass
        return qtd, total

    def limpar_cache(self):
        self.parar()
        self.pool.waitForDone(3000)
        self._memoria.clear()
        pasta = pasta_dados("miniaturas")
        for e in os.scandir(pasta):
            try:
                if e.is_file():
                    os.remove(e.path)
            except OSError:
                pass
        self.cache_limpo.emit()

    def _chegou(self, caminho, img, info, assinatura):
        self._pendentes.discard(caminho)
        if assinatura[2] != self.cor_atual().name():   # a cor mudou enquanto esta era feita
            self.pedir(caminho, 5)
            return
        self._memoria[caminho] = (assinatura, QPixmap.fromImage(img) if img is not None else None)
        self._memoria.move_to_end(caminho)
        if info:
            self._infos[caminho] = info
        while len(self._memoria) > self.LIMITE_MEMORIA:
            self._memoria.popitem(last=False)
        self.pronta.emit(caminho)


class Pastas(QObject):
    """Lista de pastas da biblioteca (salva nas configurações)."""
    mudaram = Signal()
    arquivos_mudaram = Signal()   # algo foi copiado, movido, renomeado ou excluído
    @property
    def resumo(self):
        if getattr(self, "_resumo", None) is None:
            self._resumo = ResumoPastas()
        return self._resumo

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        try:
            dados = json.loads(str(cfg.value("biblioteca_pastas", "[]")))
            self.lista = [p for p in dados if isinstance(p, str)]
        except (ValueError, TypeError):
            self.lista = []

    def _salvar(self):
        self.cfg.setValue("biblioteca_pastas", json.dumps(self.lista))

    def adicionar(self, pasta):
        pasta = os.path.normpath(pasta)
        if pasta not in self.lista:
            self.lista.append(pasta)
            self._salvar()
        self.mudaram.emit()
        return pasta

    def remover(self, pasta):
        self.lista = [p for p in self.lista if p != pasta]
        self._salvar()
        self.mudaram.emit()


# ---- leitura das pastas (sem janela) ----
def _e_modelo(nome):
    return nome.lower().endswith(EXTENSOES_ABRIR)


def conteudo_da_pasta(pasta):
    """Subpastas e modelos que estão direto dentro de uma pasta (sem descer nas subpastas)."""
    subpastas, modelos = [], []
    try:
        with os.scandir(pasta) as it:
            for e in it:
                if e.name.startswith((".", "$")):
                    continue
                try:
                    if e.is_dir(follow_symlinks=False):
                        subpastas.append(e.path)
                    elif e.is_file() and _e_modelo(e.name):
                        modelos.append(e.path)
                except OSError:
                    pass
    except OSError:
        pass
    chave = lambda p: os.path.basename(p).lower()
    return sorted(subpastas, key=chave), sorted(modelos, key=chave)


def modelos_dentro(pasta, limite=5000):
    """Todos os modelos de uma pasta e das subpastas dela (os da própria pasta primeiro)."""
    achados = []
    for raiz, dirs, nomes in os.walk(pasta):
        dirs[:] = sorted((d for d in dirs if not d.startswith((".", "$"))), key=str.lower)
        for n in sorted(nomes, key=str.lower):
            if _e_modelo(n):
                achados.append(os.path.join(raiz, n))
                if len(achados) >= limite:
                    return achados
    return achados


def resumo_da_pasta(pasta, limite=5000):
    """(quantidade de modelos, 4 exemplos para a colagem, bytes, subpastas diretas)"""
    modelos = modelos_dentro(pasta, limite)
    total = 0
    for m in modelos:
        try:
            total += os.path.getsize(m)
        except OSError:
            pass
    subpastas, _ = conteudo_da_pasta(pasta)
    return len(modelos), modelos[:4], total, len(subpastas)


# ---- ícones ----
def _icone_texto(texto, cor="#5a5f66"):
    pm = QPixmap(TAM_MINIATURA, TAM_MINIATURA)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(128, 134, 140, 38))
    m = TAM_MINIATURA // 16
    p.drawRoundedRect(m, m, TAM_MINIATURA - 2 * m, TAM_MINIATURA - 2 * m, m * 2, m * 2)
    p.setPen(QColor(cor))
    f = QFont()
    f.setPointSize(TAM_MINIATURA // 6)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, texto)
    p.end()
    return QIcon(pm)


def icone_miniatura(pm):
    """Ícone que não muda de cor quando o item é selecionado."""
    ic = QIcon(pm)
    ic.addPixmap(pm, QIcon.Mode.Selected)
    return ic


def pixmap_pasta(pngs, tam=TAM_MINIATURA):
    """Desenha uma pasta com as miniaturas de até 4 modelos de dentro (1, 2, 3 ou 4 espaços)."""
    pm = QPixmap(tam, tam)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    m = tam * 0.05
    raio = tam * 0.06
    amarelo = QColor("#e0ae3c")
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(amarelo)              # costas da pasta: a aba e uma faixa fina em cima
    p.drawRoundedRect(QRectF(m, m + tam * 0.03, tam * 0.40, tam * 0.24), raio * 0.8, raio * 0.8)
    p.drawRoundedRect(QRectF(m, m + tam * 0.10, tam - 2 * m, tam * 0.30), raio, raio)
    corpo = QRectF(m, m + tam * 0.145, tam - 2 * m, tam - 2 * m - tam * 0.145)
    p.setBrush(QColor(Tema.cor("#31363c")))
    p.drawRoundedRect(corpo, raio, raio)
    # miniaturas: 1 = inteira, 2 = lado a lado, 3 = uma grande + duas empilhadas, 4 = grade 2x2
    folga = tam * 0.04
    x0, y0 = corpo.x() + folga, corpo.y() + folga
    larg, alt = corpo.width() - 2 * folga, corpo.height() - 2 * folga
    meia_l, meia_a = (larg - folga) / 2, (alt - folga) / 2
    qtd = min(len(pngs), 4)
    if qtd <= 1:
        celulas = [QRectF(x0, y0, larg, alt)]
    elif qtd == 2:
        celulas = [QRectF(x0, y0, meia_l, alt), QRectF(x0 + meia_l + folga, y0, meia_l, alt)]
    elif qtd == 3:
        celulas = [QRectF(x0, y0, meia_l, alt),
                   QRectF(x0 + meia_l + folga, y0, meia_l, meia_a),
                   QRectF(x0 + meia_l + folga, y0 + meia_a + folga, meia_l, meia_a)]
    else:
        celulas = [QRectF(x0 + (i % 2) * (meia_l + folga), y0 + (i // 2) * (meia_a + folga), meia_l, meia_a)
                   for i in range(4)]
    p.setPen(Qt.PenStyle.NoPen)
    for i, cel in enumerate(celulas):
        p.setBrush(QColor(Tema.cor("#1f2327")))
        p.drawRoundedRect(cel, raio * 0.7, raio * 0.7)
        if i < len(pngs) and pngs[i] is not None:
            img = pngs[i]
            if not img.isNull():
                img = img.scaled(int(cel.width()), int(cel.height()), Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(int(cel.x() + (cel.width() - img.width()) / 2),
                             int(cel.y() + (cel.height() - img.height()) / 2), img)
    p.end()
    return pm


# ---- menus ----
def _menu_arquivos(parent, caminhos, abrir, adicionar):
    """Menu do botão direito em modelos da biblioteca."""
    menu = QMenu(parent)
    a_abrir = menu.addAction(T("Abrir") if len(caminhos) == 1 else T("Abrir {n} modelos juntos", n=len(caminhos)))
    a_add = menu.addAction(T("Adicionar à mesa"))
    a_fat = None
    if sys.platform == "win32" and all(c.lower().endswith(FORMATOS_FATIADOR) for c in caminhos):
        a_fat = menu.addAction(T("Abrir no fatiador ({f})", f=ler_fatiador()[0]))
    a_pasta = None
    if len(caminhos) == 1 and sys.platform == "win32":
        menu.addSeparator()
        a_pasta = menu.addAction(T("Mostrar na pasta"))
    if EXTRAS_MENU_ARQUIVOS:
        menu.addSeparator()
        _aplicar_extras(EXTRAS_MENU_ARQUIVOS, menu, list(caminhos))
    escolha = menu.exec(QCursor.pos())
    if escolha is a_abrir:
        abrir(caminhos)
    elif escolha is a_add:
        adicionar(caminhos)
    elif a_fat is not None and escolha is a_fat:
        abrir_no_fatiador(parent, caminhos)
    elif a_pasta is not None and escolha is a_pasta:
        mostrar_na_pasta(caminhos[0])


def _confirmar_muitos(parent, n):
    if n <= 20:
        return True
    r = QMessageBox.question(parent, nome_app(),
                             T("Abrir {n} modelos de uma vez? Isso pode demorar um pouco.", n=num(n, 0)),
                             QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                             QMessageBox.StandardButton.No)
    return r == QMessageBox.StandardButton.Yes


def _menu_pasta(parent, pasta, entrar, abrir, adicionar):
    """Menu do botão direito numa pasta da biblioteca."""
    menu = QMenu(parent)
    a_entrar = menu.addAction(T("Entrar na pasta"))
    menu.addSeparator()
    a_abrir = menu.addAction(T("Abrir todos juntos"))
    a_add = menu.addAction(T("Adicionar todos à mesa"))
    a_explorer = None
    if sys.platform == "win32":
        menu.addSeparator()
        a_explorer = menu.addAction(T("Mostrar no Explorer"))
    escolha = menu.exec(QCursor.pos())
    if escolha is a_entrar:
        entrar(pasta)
    elif escolha in (a_abrir, a_add):
        modelos = modelos_dentro(pasta)
        if modelos and _confirmar_muitos(parent, len(modelos)):
            (abrir if escolha is a_abrir else adicionar)(modelos)
    elif a_explorer is not None and escolha is a_explorer:
        abrir_no_explorer(pasta)


def mostrar_na_pasta(caminho):
    if sys.platform == "win32":
        subprocess.Popen(f'explorer /select,"{os.path.normpath(caminho)}"')


def abrir_no_explorer(pasta):
    if sys.platform == "win32":
        subprocess.Popen(["explorer", os.path.normpath(pasta)])


# ---- operações com arquivos (biblioteca estilo Explorer) ----
PROIBIDOS_NOME = '\\/:*?"<>|'
RESERVADOS_WINDOWS = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}
FORMATO_EFEITO = 'application/x-qt-windows-mime;value="Preferred DropEffect"'


class Cancelado(Exception):
    pass


def _norm(caminho):
    return os.path.normcase(os.path.normpath(caminho))


def mesmo_caminho(a, b):
    return bool(a) and bool(b) and _norm(a) == _norm(b)


def dentro_de(caminho, pasta):
    """True se caminho é a própria pasta ou está em algum lugar dentro dela."""
    if not caminho or not pasta:
        return False
    a, p = _norm(caminho), _norm(pasta)
    return a == p or a.startswith(p.rstrip(os.sep) + os.sep)


def nome_do_item(caminho):
    return os.path.basename(caminho.rstrip("\\/")) or caminho


def nome_invalido(nome):
    """Devolve o motivo se o nome não serve no Windows, ou "" se está tudo certo."""
    n = nome.strip()
    if not n or n in (".", ".."):
        return T("Digite um nome.")
    if any(c in n for c in PROIBIDOS_NOME):
        return T("O nome não pode ter estes caracteres: {c}", c='\\ / : * ? " < > |')
    if n.endswith("."):
        return T("O nome não pode terminar com ponto.")
    if os.path.splitext(n)[0].upper() in RESERVADOS_WINDOWS:
        return T("Esse nome é reservado pelo Windows.")
    return ""


def _separar(nome, e_pasta):
    return (nome, "") if e_pasta else os.path.splitext(nome)


def nome_livre(pasta, nome, e_pasta=False):
    """'gancho.stl' -> 'gancho (2).stl' (ou (3), (4)…) se já existir um com esse nome."""
    base, ext = _separar(nome, e_pasta)
    alvo = os.path.join(pasta, nome)
    n = 2
    while os.path.lexists(alvo):
        alvo = os.path.join(pasta, f"{base} ({n}){ext}")
        n += 1
    return alvo


def nome_de_copia(pasta, nome, e_pasta=False):
    """'gancho.stl' -> 'gancho - cópia.stl' na mesma pasta."""
    base, ext = _separar(nome, e_pasta)
    return nome_livre(pasta, f"{base} - {T('cópia')}{ext}", e_pasta)


def tamanho_de(caminho, limite=100000):
    """Bytes de um arquivo ou de tudo que tem dentro de uma pasta."""
    try:
        if not os.path.isdir(caminho):
            return os.path.getsize(caminho)
    except OSError:
        return 0
    total = vistos = 0
    for raiz, _dirs, nomes in os.walk(caminho):
        for n in nomes:
            try:
                total += os.path.getsize(os.path.join(raiz, n))
            except OSError:
                pass
            vistos += 1
            if vistos >= limite:
                return total
    return total


def _so_pastas_vazias(pasta, limite=300):
    """True se a pasta não tem nenhum arquivo (pode ter subpastas vazias), ex.: uma "Nova pasta"."""
    vistos = 0
    try:
        for _raiz, dirs, nomes in os.walk(pasta):
            if nomes:
                return False
            vistos += len(dirs)
            if vistos > limite:
                return False
    except OSError:
        return False
    return True


def para_lixeira(caminho):
    """
    Manda o arquivo ou pasta pra Lixeira (nunca apaga de vez).
    Devolve onde ele foi parar dentro da Lixeira ("" se não der pra saber) ou None se não deu certo.
    """
    try:
        f = QFile(caminho)
        if f.moveToTrash():
            novo = f.fileName()
            return "" if (not novo or mesmo_caminho(novo, caminho)) else os.path.normpath(novo)
    except Exception:
        pass
    if sys.platform == "win32":   # plano B: a função antiga do Windows, com "permitir desfazer"
        try:
            from ctypes import wintypes

            class SHFILEOPSTRUCTW(ctypes.Structure):
                _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                            ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16),
                            ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                            ("lpszProgressTitle", wintypes.LPCWSTR)]
            op = SHFILEOPSTRUCTW()
            op.wFunc = 3                                  # FO_DELETE
            op.pFrom = os.path.normpath(caminho) + "\0"   # a lista termina com dois \0
            op.fFlags = 0x40 | 0x10 | 0x04 | 0x400        # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI
            r = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
            if r == 0 and not op.fAnyOperationsAborted and not os.path.lexists(caminho):
                return ""
        except Exception as ex:
            _registrar_erro(f"lixeira {caminho}: {ex!r}")
    return None


def _copiar_arquivo(origem, destino, avancar):
    try:
        with open(origem, "rb") as fo, open(destino, "xb") as fd:
            while True:
                bloco = fo.read(4 << 20)
                if not bloco:
                    break
                fd.write(bloco)
                avancar(len(bloco))
        shutil.copystat(origem, destino)
    except BaseException:
        try:
            os.remove(destino)
        except OSError:
            pass
        raise


def copiar_item(origem, destino, avancar=lambda n: None):
    """Copia um arquivo ou uma pasta inteira para destino (que ainda não existe)."""
    if not os.path.isdir(origem):
        _copiar_arquivo(origem, destino, avancar)
        return
    os.makedirs(destino)
    try:
        for raiz, dirs, nomes in os.walk(origem):
            rel = os.path.relpath(raiz, origem)
            alvo_raiz = destino if rel == "." else os.path.join(destino, rel)
            for d in dirs:
                os.makedirs(os.path.join(alvo_raiz, d), exist_ok=True)
            for n in nomes:
                _copiar_arquivo(os.path.join(raiz, n), os.path.join(alvo_raiz, n), avancar)
        try:
            shutil.copystat(origem, destino)
        except OSError:
            pass
    except BaseException:
        shutil.rmtree(destino, ignore_errors=True)
        raise


def mover_item(origem, destino, avancar=lambda n: None, tamanho=0):
    """Move (no mesmo disco é na hora; entre discos copia e depois apaga o original)."""
    mesmo_disco = os.path.splitdrive(_norm(origem))[0] == os.path.splitdrive(_norm(destino))[0]
    if mesmo_disco:
        try:
            os.rename(origem, destino)
            avancar(tamanho)
            return
        except OSError as ex:
            if getattr(ex, "winerror", None) != 17 and ex.errno != errno.EXDEV:
                raise
    copiar_item(origem, destino, avancar)
    if os.path.isdir(origem):
        shutil.rmtree(origem)
    else:
        os.remove(origem)


def area_definir(caminhos, recortar):
    """Põe os arquivos na área de transferência do Windows (dá pra colar no Explorer também)."""
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile(c) for c in caminhos])
    efeito = QByteArray(struct.pack("<I", 2 if recortar else 5))
    md.setData(FORMATO_EFEITO, efeito)
    md.setData("application/x-meshdeck-efeito", efeito)
    QApplication.clipboard().setMimeData(md)


def area_ler():
    """(caminhos, recortado?) do que está na área de transferência."""
    md = QApplication.clipboard().mimeData()
    if md is None or not md.hasUrls():
        return [], False
    caminhos = []
    for u in md.urls():
        if u.isLocalFile() and u.toLocalFile():
            c = os.path.normpath(u.toLocalFile())
            if os.path.lexists(c):
                caminhos.append(c)
    efeito = 0
    for fmt in ("application/x-meshdeck-efeito", FORMATO_EFEITO, "Preferred DropEffect"):
        d = bytes(md.data(fmt))
        if len(d) >= 4:
            efeito = struct.unpack("<I", d[:4])[0]
            break
    return caminhos, bool(efeito & 2)


def desfazer_passo(passo, mini):
    """Volta um passo de uma operação (na ordem contrária em que foram feitos)."""
    tipo = passo[0]
    if tipo == "movido":
        _, origem, destino = passo
        if not os.path.lexists(destino):
            raise OSError(T("“{n}” não está mais lá.", n=nome_do_item(destino)))
        if os.path.lexists(origem):
            raise OSError(T("Já existe outro “{n}” no lugar original.", n=nome_do_item(origem)))
        os.makedirs(os.path.dirname(origem), exist_ok=True)
        mover_item(destino, origem)
        mini.levar_cache(destino, origem)
    elif tipo == "copiado":
        destino = passo[1]
        if os.path.lexists(destino) and para_lixeira(destino) is None:
            raise OSError(T("Não deu pra mandar “{n}” pra Lixeira.", n=nome_do_item(destino)))
    elif tipo == "criado":
        pasta = passo[1]
        if os.path.isdir(pasta):
            try:
                os.rmdir(pasta)
            except OSError:
                if para_lixeira(pasta) is None:
                    raise
    elif tipo == "lixeira":
        _, origem, na_lixeira = passo
        if not na_lixeira or not os.path.lexists(na_lixeira):
            raise OSError(T("Restaure “{n}” pela Lixeira do Windows.", n=nome_do_item(origem)))
        if os.path.lexists(origem):
            raise OSError(T("Já existe outro “{n}” no lugar original.", n=nome_do_item(origem)))
        os.makedirs(os.path.dirname(origem), exist_ok=True)
        mover_item(na_lixeira, origem)


PAPEL_TIPO = Qt.ItemDataRole.UserRole + 1   # "modelo" ou "pasta"


class NavegadorPastas:
    """
    Lógica de navegação compartilhada pela tela Biblioteca e pela aba Biblioteca:
    raiz escolhida, pasta atual, itens (pastas primeiro, depois modelos) e miniaturas.
    A classe que usa precisa ter: self.lista (QListWidget), self.mini, self.pastas, self.busca.
    """
    MAX_ARQUIVOS = 3000

    def _iniciar_navegacao(self):
        self.atual = None          # None = "Todas as pastas" (mostra cada pasta da biblioteca)
        self.itens = {}            # caminho do modelo -> item
        self.pastas_itens = {}     # caminho da pasta -> (item, exemplos)
        self._icone_espera = _icone_texto("…")
        self._icone_erro = _icone_texto("?", "#ff7a7a")
        self._em_busca = False
        self._timer_busca = QTimer()
        self._timer_busca.setSingleShot(True)
        self._timer_busca.setInterval(300)
        self._timer_busca.timeout.connect(self.carregar)
        self._busca_n = 0
        self._icone_pasta = icone_miniatura(pixmap_pasta([]))
        self._timer_visiveis = QTimer()
        self._timer_visiveis.setSingleShot(True)
        self._timer_visiveis.setInterval(25)
        self._timer_visiveis.timeout.connect(self._pedir_visiveis)
        self._pastas_sujas = set()
        self._timer_pastas = QTimer()
        self._timer_pastas.setSingleShot(True)
        self._timer_pastas.setInterval(60)
        self._timer_pastas.timeout.connect(self._pintar_sujas)
        self._timer_status = QTimer()
        self._timer_status.setSingleShot(True)
        self._timer_status.setInterval(80)
        self._timer_status.timeout.connect(self._itens_mudaram)
        self.lista.verticalScrollBar().valueChanged.connect(lambda _v: self._timer_visiveis.start())
        self.lista.verticalScrollBar().rangeChanged.connect(lambda *_: self._timer_visiveis.start())
        self.mini.cor_mudou.connect(self._cor_mudou)
        self.pastas.resumo.pronto.connect(self._resumo_chegou)

    def _itens_mudaram(self):
        """Alguma pasta sem modelos saiu da lista (a biblioteca atualiza o rodapé)."""

    # --- onde estou ---
    def raizes(self):
        return list(self.pastas.lista)

    def raiz_de(self, caminho):
        if caminho is None:
            return None
        norm = os.path.normcase(os.path.normpath(caminho))
        for r in self.raizes():
            rn = os.path.normcase(os.path.normpath(r))
            if norm == rn or norm.startswith(rn + os.sep):
                return r
        return None

    def pode_voltar(self):
        if self.atual is None:
            return False
        if self.raiz_de(self.atual) == self.atual:
            return len(self.raizes()) > 1 and self.raiz_escolhida() is None
        return True

    def pai(self):
        if self.atual is None:
            return None
        if self.raiz_de(self.atual) == self.atual:
            return None
        return os.path.dirname(self.atual)

    def entrar(self, pasta):
        self.atual = pasta
        self.busca.blockSignals(True)
        self.busca.clear()
        self.busca.blockSignals(False)
        self.carregar()

    def voltar(self):
        if self.pode_voltar():
            self.entrar(self.pai())

    def _busca_mudou(self, *_):
        self._timer_busca.start()

    def _ligar_atalhos_voltar(self):
        """Backspace e o botão lateral "voltar" do mouse também voltam uma pasta."""
        self.lista.installEventFilter(self)
        self.lista.viewport().installEventFilter(self)

    def _filtro_voltar(self, obj, ev):
        tipo = ev.type()
        if tipo in (QEvent.Type.Show, QEvent.Type.Resize) and hasattr(self, "_timer_visiveis"):
            self._timer_visiveis.start()
        if tipo == QEvent.Type.KeyPress and ev.key() == Qt.Key.Key_Backspace and not self._em_busca:
            self.voltar()
            return True
        if tipo == QEvent.Type.MouseButtonPress and ev.button() == Qt.MouseButton.BackButton:
            self.voltar()
            return True
        return False

    def _atualizar_botao_voltar(self):
        self.b_voltar.setEnabled(self.pode_voltar() and not self._em_busca)

    # --- preencher a lista ---
    def _texto_pasta(self, pasta, nome=None):
        r = self.pastas.resumo.dados.get(pasta)
        nome = nome or os.path.basename(pasta.rstrip(chr(92) + '/')) or pasta
        return f"{nome}\n{T('Modelos: {n}', n=num(r[0], 0) if r else '…')}"

    def _adicionar_pasta(self, pasta, nome=None):
        r = self.pastas.resumo.pedir(pasta)     # conta em segundo plano; a pasta já aparece
        if r is not None and r[4]:              # pasta sem modelos (mas com outros arquivos): esconde
            return None
        it = QListWidgetItem(self._icone_pasta, self._texto_pasta(pasta, nome))
        it.setData(Qt.ItemDataRole.UserRole, pasta)
        it.setData(PAPEL_TIPO, "pasta")
        it.setToolTip(pasta)
        self.lista.addItem(it)
        self.pastas_itens[pasta] = (it, r[1] if r else [])
        return it

    def _resumo_chegou(self, pasta):
        e = self.pastas_itens.get(pasta)
        if e is None:
            return
        it, r = e[0], self.pastas.resumo.dados[pasta]
        try:
            if r[4]:
                self.pastas_itens.pop(pasta, None)
                self.lista.takeItem(self.lista.row(it))
                self._timer_status.start()
                return
            it.setText(self._texto_pasta(pasta))
        except RuntimeError:
            self.pastas_itens.pop(pasta, None)
            return
        self.pastas_itens[pasta] = (it, r[1])
        self._timer_visiveis.start()

    def _pintar_pasta(self, pasta):
        it, exemplos = self.pastas_itens[pasta]
        it.setIcon(icone_miniatura(pixmap_pasta([self.mini.pixmap(ex) for ex in exemplos])))

    def _pintar_sujas(self):
        lote = [self._pastas_sujas.pop() for _ in range(min(6, len(self._pastas_sujas)))]
        for pasta in lote:
            if pasta in self.pastas_itens:
                try:
                    self._pintar_pasta(pasta)
                except RuntimeError:
                    self.pastas_itens.pop(pasta, None)
        if self._pastas_sujas:
            self._timer_pastas.start()

    def _adicionar_modelo(self, caminho):
        it = QListWidgetItem(self._icone_espera, os.path.basename(caminho))
        it.setData(Qt.ItemDataRole.UserRole, caminho)
        it.setData(PAPEL_TIPO, "modelo")
        it.setToolTip(caminho)
        self.lista.addItem(it)
        self.itens[caminho] = it

    def _linhas_visiveis(self):
        """(primeira, última) linha da lista que aparece na tela, com uma folga."""
        n = self.lista.count()
        area = self.lista.viewport().rect()
        if n == 0 or not self.lista.isVisible() or area.height() < 10:
            return 0, -1
        a, b = 0, n                     # busca binária: os itens estão em ordem de cima para baixo
        while a < b:
            m = (a + b) // 2
            if self.lista.visualItemRect(self.lista.item(m)).bottom() < 0:
                a = m + 1
            else:
                b = m
        primeira, b = a, n
        while a < b:
            m = (a + b) // 2
            if self.lista.visualItemRect(self.lista.item(m)).top() <= area.bottom():
                a = m + 1
            else:
                b = m
        folga = max(4, a - primeira)
        return max(0, primeira - folga // 2), min(n, a + folga) - 1

    def _pedir_visiveis(self):
        """Busca as miniaturas do que está na tela (e um pouco em volta), nunca da pasta inteira."""
        primeira, ultima = self._linhas_visiveis()
        self._vez = getattr(self, "_vez", 0) + 1     # os pedidos mais novos passam na frente
        for i in range(primeira, ultima + 1):
            it = self.lista.item(i)
            caminho = it.data(Qt.ItemDataRole.UserRole)
            if it.data(PAPEL_TIPO) == "pasta":
                e = self.pastas_itens.get(caminho)
                if e is None:
                    continue
                faltam = [ex for ex in e[1] if not self.mini.pedir(ex, self._vez)]
                if e[1] and len(faltam) < len(e[1]):
                    self._pastas_sujas.add(caminho)
                    self._timer_pastas.start()
            elif self.mini.pedir(caminho, self._vez):
                self._por_icone(it, caminho)
        # quem ficou longe devolve a imagem (a memória não cresce com a pasta)
        for caminho in [c for c in getattr(self, "_com_icone", ())]:
            it = self.itens.get(caminho)
            if it is None:
                self._com_icone.discard(caminho)
                continue
            linha = self.lista.row(it)
            if linha < primeira - 300 or linha > ultima + 300:
                it.setIcon(self._icone_espera)
                self._com_icone.discard(caminho)

    def _por_icone(self, it, caminho):
        pm = self.mini.pixmap(caminho)
        it.setIcon(icone_miniatura(pm) if pm is not None else self._icone_erro)
        if not hasattr(self, "_com_icone"):
            self._com_icone = set()
        self._com_icone.add(caminho)

    def _cor_mudou(self):
        self._timer_visiveis.start()

    def _preencher(self):
        """Monta a lista; devolve a quantidade de modelos mostrados."""
        self.lista.clear()
        self.itens = {}
        self.pastas_itens = {}
        self._com_icone = set()
        self._busca_n += 1
        self._timer_visiveis.start()
        termo = self.busca.text().strip().lower()
        self._em_busca = bool(termo)
        if self.atual is not None and not os.path.isdir(self.atual):
            self.atual = self.raiz_escolhida()
        if self.atual is None and self.raiz_escolhida() is not None:
            self.atual = self.raiz_escolhida()

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            especial = getattr(self, "_especial", None)
            if especial == "recentes":   # modelos abertos por último (filtrados pela busca, se houver)
                n = 0
                for c in self._recentes():
                    if os.path.isfile(c) and (not termo or termo in os.path.basename(c).lower()):
                        self._adicionar_modelo(c)
                        n += 1
                return n
            if termo:   # busca: procura nas subpastas em segundo plano e mostra os modelos achados
                base, vez = [self.atual] if self.atual else self.raizes(), self._busca_n

                def procurar():
                    achados = []
                    for b in base:
                        for c in modelos_dentro(b, self.MAX_ARQUIVOS * 4):
                            if termo in os.path.basename(c).lower():
                                achados.append(c)
                                if len(achados) >= self.MAX_ARQUIVOS:
                                    return achados
                    return achados
                self.pastas.resumo.trabalhos.fazer(procurar, lambda r, _e: self._busca_chegou(vez, r or []), 9)
                return 0
            if self.atual is None:   # "Todas as pastas": cada pasta da biblioteca vira um item
                for r in self.raizes():
                    if os.path.isdir(r):
                        self._adicionar_pasta(r)
                return 0
            subpastas, modelos = self._ordenar(*conteudo_da_pasta(self.atual))
            for s in subpastas:
                self._adicionar_pasta(s)
            for c in modelos[:self.MAX_ARQUIVOS]:
                self._adicionar_modelo(c)
            return len(modelos)
        finally:
            QApplication.restoreOverrideCursor()

    def _recentes(self):
        return []

    def _ordenar(self, subpastas, modelos):
        """Ordem escolhida em "Ordenar" (as pastas sempre vêm antes dos modelos)."""
        campo, decrescente = getattr(self, "ordem", ("nome", False))

        def data(c):
            try:
                return os.path.getmtime(c)
            except OSError:
                return 0

        def tamanho(c):
            try:
                return os.path.getsize(c)
            except OSError:
                return 0
        nome = lambda c: os.path.basename(c).lower()
        chave_pasta = data if campo == "data" else nome
        chave_modelo = {"data": data, "tamanho": tamanho,
                        "tipo": lambda c: (os.path.splitext(c)[1].lower(), nome(c))}.get(campo, nome)
        return (sorted(subpastas, key=chave_pasta, reverse=decrescente),
                sorted(modelos, key=chave_modelo, reverse=decrescente))

    def _busca_chegou(self, vez, achados):
        if vez != self._busca_n:      # a pessoa já mudou a busca ou de pasta
            return
        for c in achados:
            self._adicionar_modelo(c)
        self._mostrar_quantidade(len(achados))
        self._timer_visiveis.start()
        self._timer_status.start()

    def _mostrar_quantidade(self, n):
        self.lb_qtd.setText(T("Modelos: {n}", n=num(n, 0)))

    def _miniatura_chegou(self, caminho):
        # a miniatura pode chegar depois que a lista foi trocada ou esvaziada: aí o item já não existe
        it = self.itens.get(caminho)
        if it is not None:
            try:
                self._por_icone(it, caminho)
            except RuntimeError:
                self.itens.pop(caminho, None)
        for pasta, (_it, exemplos) in self.pastas_itens.items():
            if caminho in exemplos:
                self._pastas_sujas.add(pasta)
                self._timer_pastas.start()

    def _duplo_clique(self, it):
        tipo = it.data(PAPEL_TIPO)
        if tipo == "pasta":
            self.entrar(it.data(Qt.ItemDataRole.UserRole))
        else:
            self.abrir_pedido.emit([it.data(Qt.ItemDataRole.UserRole)])

    def _menu(self, pos):
        it = self.lista.itemAt(pos)
        if it is None:
            return
        if it.data(PAPEL_TIPO) == "pasta":
            self.lista.clearSelection()
            it.setSelected(True)
            _menu_pasta(self, it.data(Qt.ItemDataRole.UserRole), self.entrar,
                        self.abrir_pedido.emit, self.adicionar_pedido.emit)
            return
        if not it.isSelected():
            self.lista.clearSelection()
            it.setSelected(True)
        caminhos = [i.data(Qt.ItemDataRole.UserRole) for i in self.lista.selectedItems()
                    if i.data(PAPEL_TIPO) == "modelo"]
        if caminhos:
            _menu_arquivos(self, caminhos, self.abrir_pedido.emit, self.adicionar_pedido.emit)

    def _caminho_html(self):
        """Caminho clicável: Pasta › Subpasta › Atual"""
        if self._em_busca:
            return f"<b>{T('Resultados da busca')}</b>"
        if self.atual is None:
            return f"<b>{T('Todas as pastas')}</b>"
        raiz = self.raiz_de(self.atual) or self.atual
        partes = []
        if len(self.raizes()) > 1 and self.raiz_escolhida() is None:
            partes.append(("*", T("Todas as pastas")))
        partes.append((raiz, os.path.basename(raiz.rstrip("\\/")) or raiz))
        rel = os.path.relpath(self.atual, raiz)
        if rel != ".":
            acumulado = raiz
            for pedaco in rel.split(os.sep):
                acumulado = os.path.join(acumulado, pedaco)
                partes.append((acumulado, pedaco))
        html = []
        for i, (destino, nome) in enumerate(partes):
            nome = nome.replace("&", "&amp;").replace("<", "&lt;")
            if i == len(partes) - 1:
                html.append(f"<b>{nome}</b>")
            else:
                html.append(f'<a href="{destino}" style="color:{COR_DESTAQUE}; text-decoration:none">{nome}</a>')
        return "  ›  ".join(html)

    def _caminho_clicado(self, destino):
        self.entrar(None if destino == "*" else destino)


class Progresso:
    """Janelinha de progresso (só aparece se a operação demorar)."""

    def __init__(self, parent, titulo, total, qtd):
        self.total = max(1, total)
        self.feito = 0
        self._t = 0.0
        self.dlg = None
        if total > 30 * 1024 * 1024 or qtd > 30:
            self.dlg = QProgressDialog(titulo, T("Cancelar"), 0, 1000, parent)
            self.dlg.setWindowTitle(nome_app())
            self.dlg.setWindowModality(Qt.WindowModality.WindowModal)
            self.dlg.setMinimumDuration(400)
            self.dlg.setAutoClose(False)
            self.dlg.setAutoReset(False)
            self.dlg.setValue(0)

    def texto(self, t):
        if self.dlg:
            self.dlg.setLabelText(t)
            QApplication.processEvents()

    def __call__(self, n):
        self.feito += n
        if self.dlg is None:
            return
        agora = time.monotonic()
        if agora - self._t > 0.05:
            self._t = agora
            self.dlg.setValue(min(999, int(1000 * self.feito / self.total)))
            QApplication.processEvents()
        if self.dlg.wasCanceled():
            raise Cancelado()

    def fechar(self):
        if self.dlg:
            self.dlg.close()
            self.dlg.deleteLater()
            self.dlg = None


def _descricao_arquivo(caminho):
    try:
        st = os.stat(caminho)
    except OSError:
        return ""
    if os.path.isdir(caminho):
        return T("Pasta · modificada em {d}", d=data_hora(st.st_mtime))
    return f"{num(st.st_size / (1024 * 1024), 2)} MB · {data_hora(st.st_mtime)}"


class DialogoConflito(QDialog):
    """Já existe um item com o mesmo nome: substituir, manter os dois ou pular."""

    def __init__(self, parent, origem, alvo, restantes):
        super().__init__(parent)
        self.setWindowTitle(T("Arquivo com o mesmo nome"))
        self.escolha = None
        v = QVBoxLayout(self)
        v.setSpacing(10)
        t = QLabel(T("Já existe “{n}” na pasta “{p}”.", n=nome_do_item(alvo), p=nome_do_item(os.path.dirname(alvo))))
        t.setObjectName("nome")
        t.setWordWrap(True)
        v.addWidget(t)
        info = QLabel(f"<b>{T('O que está chegando')}:</b> {_descricao_arquivo(origem)}<br>"
                      f"<b>{T('O que já está lá')}:</b> {_descricao_arquivo(alvo)}")
        info.setTextFormat(Qt.TextFormat.RichText)
        info.setObjectName("fraco")
        v.addWidget(info)
        base, ext = _separar(nome_do_item(alvo), os.path.isdir(alvo))
        botoes = (("substituir", T("Substituir"), T("O que já está lá vai pra Lixeira")),
                  ("dois", T("Manter os dois"), T("O novo fica como “{n}”", n=f"{base} (2){ext}")),
                  ("pular", T("Pular"), T("Não mexe nesse item")))
        for chave, texto, dica in botoes:
            b = QPushButton(f"{texto}   ·   {dica}")
            b.setStyleSheet("text-align: left; padding: 8px 12px;")
            if chave == "dois":
                b.setObjectName("principal")
                b.setDefault(True)
            b.clicked.connect(lambda _=False, k=chave: self._escolher(k))
            v.addWidget(b)
        self.cb_todos = QCheckBox(T("Fazer o mesmo nos próximos {n} itens repetidos", n=restantes))
        self.cb_todos.setVisible(restantes > 0)
        v.addWidget(self.cb_todos)
        b = QPushButton(T("Cancelar tudo"))
        b.clicked.connect(self.reject)
        v.addWidget(b, 0, Qt.AlignmentFlag.AlignRight)
        self.setMinimumWidth(460)

    @property
    def para_todos(self):
        return self.cb_todos.isVisible() and self.cb_todos.isChecked()

    def _escolher(self, k):
        self.escolha = k
        self.accept()


class DialogoEscolherPasta(QDialog):
    """Lista das pastas da biblioteca (com subpastas) pra escolher o destino."""

    def __init__(self, parent, raizes, qtd):
        super().__init__(parent)
        self.setWindowTitle(T("Mover ou copiar para…"))
        self.resultado = None
        self.resize(440, 520)
        v = QVBoxLayout(self)
        t = QLabel(T("Para onde vão os {n} itens?", n=qtd) if qtd > 1 else T("Para onde vai o item?"))
        t.setObjectName("nome")
        v.addWidget(t)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderHidden(True)
        self.arvore.itemExpanded.connect(self._expandiu)
        self.arvore.itemDoubleClicked.connect(lambda *_: self._ok(True))
        for r in raizes:
            it = QTreeWidgetItem([nome_do_item(r)])
            it.setData(0, Qt.ItemDataRole.UserRole, r)
            it.setToolTip(0, r)
            self._talvez_filhos(it, r)
            self.arvore.addTopLevelItem(it)
        if self.arvore.topLevelItemCount():
            self.arvore.setCurrentItem(self.arvore.topLevelItem(0))
        v.addWidget(self.arvore, 1)
        linha = QHBoxLayout()
        b = QPushButton(T("Outra pasta…"))
        b.clicked.connect(self._outra)
        linha.addWidget(b)
        linha.addStretch(1)
        b = QPushButton(T("Cancelar"))
        b.clicked.connect(self.reject)
        linha.addWidget(b)
        b = QPushButton(T("Copiar para cá"))
        b.clicked.connect(lambda: self._ok(False))
        linha.addWidget(b)
        b = QPushButton(T("Mover para cá"))
        b.setObjectName("principal")
        b.setDefault(True)
        b.clicked.connect(lambda: self._ok(True))
        linha.addWidget(b)
        v.addLayout(linha)

    @staticmethod
    def _talvez_filhos(it, pasta):
        subs, _ = conteudo_da_pasta(pasta)
        if subs:
            it.addChild(QTreeWidgetItem(["…"]))   # marcador; as subpastas de verdade vêm ao abrir

    def _expandiu(self, it):
        if it.childCount() == 1 and it.child(0).data(0, Qt.ItemDataRole.UserRole) is None:
            it.takeChild(0)
            subs, _ = conteudo_da_pasta(it.data(0, Qt.ItemDataRole.UserRole))
            for s in subs:
                f = QTreeWidgetItem([nome_do_item(s)])
                f.setData(0, Qt.ItemDataRole.UserRole, s)
                self._talvez_filhos(f, s)
                it.addChild(f)

    def _outra(self):
        pasta = QFileDialog.getExistingDirectory(self, T("Escolher pasta de destino"))
        if pasta:
            caixa = QMessageBox(QMessageBox.Icon.Question, nome_app(),
                                T("O que fazer com os itens em “{p}”?", p=os.path.normpath(pasta)), parent=self)
            b_mover = caixa.addButton(T("Mover para cá"), QMessageBox.ButtonRole.AcceptRole)
            b_copiar = caixa.addButton(T("Copiar para cá"), QMessageBox.ButtonRole.AcceptRole)
            caixa.addButton(T("Cancelar"), QMessageBox.ButtonRole.RejectRole)
            caixa.exec()
            if caixa.clickedButton() in (b_mover, b_copiar):
                self.resultado = (os.path.normpath(pasta), caixa.clickedButton() is b_mover)
                self.accept()

    def _ok(self, mover):
        it = self.arvore.currentItem()
        pasta = it.data(0, Qt.ItemDataRole.UserRole) if it else None
        if pasta:
            self.resultado = (pasta, mover)
            self.accept()


class Aviso(QFrame):
    """Aviso no rodapé da biblioteca ("3 itens movidos…  [Desfazer]")."""

    def __init__(self, ao_desfazer):
        super().__init__()
        self.setObjectName("aviso")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 6, 6, 6)
        self.lb = QLabel("")
        self.lb.setWordWrap(True)
        lay.addWidget(self.lb, 1)
        self.b_desfazer = QPushButton(T("Desfazer"))
        self.b_desfazer.setObjectName("principal")
        self.b_desfazer.clicked.connect(ao_desfazer)
        lay.addWidget(self.b_desfazer)
        b = QToolButton()
        b.setText("✕")
        b.setObjectName("fechar_aviso")
        b.clicked.connect(self.hide)
        lay.addWidget(b)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def mostrar(self, texto, desfazer=False, segundos=8):
        self.lb.setText(texto)
        self.b_desfazer.setVisible(desfazer)
        self.show()
        self._timer.start(segundos * 1000)


def tamanho_legivel(b):
    """Tamanho de arquivo como o Explorer mostra: KB para os pequenos, MB para os grandes."""
    if b < 1024 * 1024:
        return f"{num(max(1, b / 1024) if b else 0, 0)} KB"
    return f"{num(b / (1024 * 1024), 1)} MB"


class DelegadoNome(QStyledItemDelegate):
    """Renomear direto na miniatura (F2): a caixinha aparece no lugar do nome."""
    renomear = Signal(str, str)

    def createEditor(self, parent, option, index):
        ed = QLineEdit(parent)
        ed.setObjectName("editor_nome")
        if self.parent().viewMode() == QListView.ViewMode.IconMode:
            ed.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return ed

    def setEditorData(self, ed, index):
        caminho = index.data(Qt.ItemDataRole.UserRole) or ""
        nome = nome_do_item(caminho)
        ed.setText(nome)
        fim = len(os.path.splitext(nome)[0]) if index.data(PAPEL_TIPO) == "modelo" else len(nome)

        def selecionar():   # como no Windows: só o nome, sem a extensão
            try:
                ed.setSelection(0, fim)
            except RuntimeError:
                pass
        QTimer.singleShot(0, selecionar)

    def setModelData(self, ed, model, index):
        self.renomear.emit(index.data(Qt.ItemDataRole.UserRole) or "", ed.text())

    @staticmethod
    def _duas_linhas(texto, fonte, largura):
        """Quebra o nome em até 2 linhas; o que sobra vira reticências."""
        fm = QFontMetrics(fonte)
        if fm.horizontalAdvance(texto) <= largura:
            return [texto]
        lay = QTextLayout(texto, fonte)
        op = QTextOption()
        op.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        lay.setTextOption(op)
        lay.beginLayout()
        lin = lay.createLine()
        lin.setLineWidth(largura)
        n = lin.textLength()
        lay.endLayout()
        return [texto[:n].rstrip(), fm.elidedText(texto[n:].lstrip(), Qt.TextElideMode.ElideMiddle, largura)]

    def _textos(self, index):
        """(nome, linha de baixo, tamanho, data) do item."""
        caminho = index.data(Qt.ItemDataRole.UserRole) or ""
        texto = (index.data(Qt.ItemDataRole.DisplayRole) or "").split("\n")
        if index.data(PAPEL_TIPO) == "pasta":
            return texto[0], texto[1] if len(texto) > 1 else "", "", ""
        painel = getattr(self.parent(), "painel", None)
        nome, ext = os.path.splitext(texto[0])
        ext = ext.lstrip(".").upper()
        st = painel.mini.medidas(caminho) if painel is not None else None
        mb = tamanho_legivel(st[1]) if st else ""
        baixo = f"{ext}  ·  {mb}" if mb else ext
        if painel is not None and (painel._em_busca or painel._especial):
            baixo = f"{ext}  ·  {os.path.basename(os.path.dirname(caminho))}"      # na busca importa onde está
        return nome, baixo, mb, data_hora(st[0] / 1e9) if st else ""

    def sizeHint(self, option, index):
        view = self.parent()
        if view.viewMode() == QListView.ViewMode.IconMode and view.gridSize().isValid():
            g = view.gridSize()
            return QSize(g.width() - 8, g.height() - 8)
        return QSize(200, view.iconSize().height() + 12)

    def paint(self, painter, option, index):
        view = self.parent()
        em_grade = view.viewMode() == QListView.ViewMode.IconMode
        sel = bool(option.state & QStyle.StateFlag.State_Selected)
        mouse = bool(option.state & QStyle.StateFlag.State_MouseOver)
        fundo = index.data(Qt.ItemDataRole.BackgroundRole)
        alvo = isinstance(fundo, QBrush) and fundo.style() != Qt.BrushStyle.NoBrush     # vai soltar aqui
        r = QRectF(option.rect).adjusted(1, 1, -1, -1)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if sel or alvo:
            painter.setPen(QPen(QColor(Tema.cor(COR_DESTAQUE)), 1.4))
            painter.setBrush(QColor(Tema.cor("#16302d")))
        elif mouse:
            painter.setPen(QPen(QColor(Tema.cor("#3c4248")), 1))
            painter.setBrush(QColor(Tema.cor("#272b30")))
        elif em_grade:
            painter.setPen(QPen(QColor(Tema.cor("#2a2e33")), 1))
            painter.setBrush(QColor(Tema.cor("#202428")))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(r, 12 if em_grade else 8, 12 if em_grade else 8)
        nome, baixo, mb, data = self._textos(index)
        ic = index.data(Qt.ItemDataRole.DecorationRole)
        t = view.iconSize().width()
        cor_nome = QColor(Tema.cor("#eceef0"))
        cor_fraca = QColor(Tema.cor("#8a9097"))
        f1 = QFont(option.font)
        f1.setWeight(QFont.Weight.DemiBold if index.data(PAPEL_TIPO) == "pasta" else QFont.Weight.Medium)
        f2 = QFont(option.font)
        f2.setPixelSize(11)
        if em_grade:
            x = r.x() + (r.width() - t) / 2
            if isinstance(ic, QIcon):
                ic.paint(painter, QRect(int(x), int(r.y() + 8), t, t))
            y = r.y() + 8 + t + 6
            painter.setFont(f1)
            painter.setPen(cor_nome)
            alt = QFontMetrics(f1).height()
            for lin in self._duas_linhas(nome, f1, r.width() - 16):
                painter.drawText(QRectF(r.x() + 8, y, r.width() - 16, alt), Qt.AlignmentFlag.AlignHCenter, lin)
                y += alt
            painter.setFont(f2)
            painter.setPen(cor_fraca)
            fm = QFontMetrics(f2)
            painter.drawText(QRectF(r.x() + 8, y + 1, r.width() - 16, fm.height()), Qt.AlignmentFlag.AlignHCenter,
                             fm.elidedText(baixo, Qt.TextElideMode.ElideRight, int(r.width() - 16)))
        else:
            if isinstance(ic, QIcon):
                ic.paint(painter, QRect(int(r.x() + 8), int(r.y() + (r.height() - t) / 2), t, t))
            x = r.x() + 8 + t + 12
            fim = r.right() - 14
            painter.setFont(f2)
            painter.setPen(cor_fraca)
            meio = Qt.AlignmentFlag.AlignVCenter
            if r.width() > 620 and data:
                painter.drawText(QRectF(fim - 130, r.y(), 130, r.height()), meio | Qt.AlignmentFlag.AlignRight, data)
                fim -= 150
            if r.width() > 380:
                painter.drawText(QRectF(fim - 130, r.y(), 130, r.height()), meio | Qt.AlignmentFlag.AlignRight, baixo)
                fim -= 142
            painter.setFont(f1)
            painter.setPen(cor_nome)
            painter.drawText(QRectF(x, r.y(), fim - x, r.height()), meio,
                             QFontMetrics(f1).elidedText(nome, Qt.TextElideMode.ElideMiddle, int(max(20, fim - x))))
        painter.restore()

    def updateEditorGeometry(self, ed, option, index):
        r = option.rect
        view = self.parent()
        h = max(ed.sizeHint().height(), 26)
        if view.viewMode() == QListView.ViewMode.IconMode:
            ed.setGeometry(r.x() + 4, r.y() + 8 + view.iconSize().height() + 4, r.width() - 8, h)
        else:
            x = r.x() + view.iconSize().width() + 16
            ed.setGeometry(x, r.y() + (r.height() - h) // 2, max(140, min(420, r.right() - x - 10)), h)


class GradeArquivos(QListWidget):
    """A grade de miniaturas de uma janela: arrastar pra fora, pra outra janela, e receber do Explorer."""

    def __init__(self, painel):
        super().__init__()
        self.painel = painel
        self._destaque = None
        self._grade_base = None   # tamanho mínimo de cada cartão; a sobra da largura é dividida entre eles
        self.setObjectName("grade")
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setDropIndicatorShown(False)
        self.setMouseTracking(True)

    def showEvent(self, e):
        super().showEvent(e)
        self.painel._timer_visiveis.start()

    # --- os cartões ocupam toda a largura (como no Explorer) ---
    def definir_grade(self, base):
        self._grade_base = base
        if base is None:
            self.setGridSize(QSize())
        else:
            self._ajustar_grade()

    def _ajustar_grade(self):
        base = self._grade_base
        if base is None:
            return
        # o Qt sempre reserva o lugar da barra de rolagem: conta com ele, senão a última coluna não cabe
        barra = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent, None, self)
        largura = self.maximumViewportSize().width() - barra - 2 * self.frameWidth() - 2
        colunas = max(1, largura // base.width())
        novo = QSize(max(base.width(), largura // colunas), base.height())
        if novo != self.gridSize():
            self.setGridSize(novo)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._ajustar_grade()
        if hasattr(self.painel, "_timer_visiveis"):
            self.painel._timer_visiveis.start()

    # --- arrastar daqui ---
    def mimeTypes(self):
        return ["text/uri-list"]

    def mimeData(self, itens):
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(i.data(Qt.ItemDataRole.UserRole)) for i in itens
                    if i.data(Qt.ItemDataRole.UserRole)])
        return md

    def supportedDropActions(self):
        return Qt.DropAction.CopyAction | Qt.DropAction.MoveAction

    def startDrag(self, acoes):
        itens = [i for i in self.selectedItems() if i.flags() & Qt.ItemFlag.ItemIsDragEnabled]
        if not itens:
            return
        drag = QDrag(self)
        drag.setMimeData(self.mimeData(itens))
        pm = itens[0].icon().pixmap(72, 72)
        if len(itens) > 1 and not pm.isNull():
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(COR_DESTAQUE))
            p.drawEllipse(QRectF(pm.width() - 30, 0, 30, 22))
            p.setPen(QColor("white"))
            f = QFont()
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(pm.width() - 30, 0, 30, 22), Qt.AlignmentFlag.AlignCenter, str(len(itens)))
            p.end()
        if not pm.isNull():
            drag.setPixmap(pm)
        drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction, Qt.DropAction.MoveAction)

    # --- soltar aqui ---
    @staticmethod
    def _caminhos(e):
        md = e.mimeData()
        if md is None or not md.hasUrls():
            return []
        return [os.path.normpath(u.toLocalFile()) for u in md.urls() if u.isLocalFile() and u.toLocalFile()]

    def _alvo(self, e):
        it = self.itemAt(e.position().toPoint())
        if it is not None and it.data(PAPEL_TIPO) == "pasta":
            return it.data(Qt.ItemDataRole.UserRole), it
        return self.painel.pasta_destino(), None

    @staticmethod
    def _mover(e):
        if isinstance(e.source(), (GradeArquivos, ArvorePastas)):          # de dentro do MeshDeck: move (Ctrl copia)
            return not (e.modifiers() & Qt.KeyboardModifier.ControlModifier)
        return bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)   # do Explorer: copia (Shift move)

    @staticmethod
    def _pode(caminhos, pasta, mover):
        if not pasta or not caminhos:
            return False
        for c in caminhos:
            if mesmo_caminho(c, pasta) or (os.path.isdir(c) and dentro_de(pasta, c)):
                return False
        if mover and all(mesmo_caminho(os.path.dirname(c), pasta) for c in caminhos):
            return False
        return True

    def _destacar(self, it):
        if self._destaque is it:
            return
        if self._destaque is not None:
            try:
                self._destaque.setBackground(QBrush())
            except RuntimeError:
                pass
        self._destaque = it
        if it is not None:
            it.setBackground(QColor(0, 174, 155, 90))

    def dragEnterEvent(self, e):
        if self._caminhos(e):
            e.setDropAction(Qt.DropAction.MoveAction if self._mover(e) else Qt.DropAction.CopyAction)
            e.accept()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        caminhos = self._caminhos(e)
        pasta, it = self._alvo(e)
        mover = self._mover(e)
        if not self._pode(caminhos, pasta, mover):
            self._destacar(None)
            QToolTip.hideText()
            e.ignore()
            return
        self._destacar(it)
        e.setDropAction(Qt.DropAction.MoveAction if mover else Qt.DropAction.CopyAction)
        e.accept()
        texto = (T("Mover para “{p}”", p=nome_do_item(pasta)) if mover
                 else T("Copiar para “{p}”", p=nome_do_item(pasta)))
        QToolTip.showText(self.viewport().mapToGlobal(e.position().toPoint()) + QPoint(18, 18), texto, self)

    def dragLeaveEvent(self, e):
        self._destacar(None)
        QToolTip.hideText()
        super().dragLeaveEvent(e)

    def dropEvent(self, e):
        caminhos = self._caminhos(e)
        pasta, _it = self._alvo(e)
        mover = self._mover(e)
        self._destacar(None)
        QToolTip.hideText()
        if not self._pode(caminhos, pasta, mover):
            e.ignore()
            return
        # avisa quem arrastou que foi "cópia": assim nem o Explorer nem a lista apagam nada por conta própria
        e.setDropAction(Qt.DropAction.CopyAction)
        e.accept()
        bib = self.painel.bib
        QTimer.singleShot(50, lambda: bib.transferir(caminhos, pasta, mover))


class DelegadoArvore(QStyledItemDelegate):
    """Pasta adicionada: cartãozinho com nome, onde ela fica e quantos modelos tem. Subpasta: linha simples."""

    def __init__(self, arvore):
        super().__init__(arvore)
        self.arvore = arvore

    def sizeHint(self, option, index):
        return QSize(100, 54 if not index.parent().isValid() else 30)

    def paint(self, painter, option, index):
        raiz = not index.parent().isValid()
        sel = bool(option.state & QStyle.StateFlag.State_Selected)
        mouse = bool(option.state & QStyle.StateFlag.State_MouseOver)
        fundo = index.data(Qt.ItemDataRole.BackgroundRole)
        alvo = isinstance(fundo, QBrush) and fundo.style() != Qt.BrushStyle.NoBrush
        r = QRectF(option.rect).adjusted(0, 2 if raiz else 1, -2, -2 if raiz else -1)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if sel or alvo:
            painter.setPen(QPen(QColor(Tema.cor(COR_DESTAQUE)), 1) if raiz or alvo else Qt.PenStyle.NoPen)
            painter.setBrush(QColor(Tema.cor("#16302d")))
        elif mouse or raiz:
            painter.setPen(QPen(QColor(Tema.cor("#2a2e33")), 1) if raiz else Qt.PenStyle.NoPen)
            painter.setBrush(QColor(Tema.cor("#272b30" if mouse else "#1b1e21")))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(r, 9 if raiz else 6, 9 if raiz else 6)
        caminho = index.data(Qt.ItemDataRole.UserRole) or ""
        nome = index.data(Qt.ItemDataRole.DisplayRole) or ""
        t = 22 if raiz else 16
        icone_pasta_cor(painter, r.x() + 9, r.y() + (r.height() - t) / 2, t)
        x, fim = r.x() + 9 + t + 9, r.right() - 8
        f1 = QFont(option.font)
        f1.setWeight(QFont.Weight.DemiBold if raiz else QFont.Weight.Normal)
        f2 = QFont(option.font)
        f2.setPixelSize(11)
        fm1, fm2 = QFontMetrics(f1), QFontMetrics(f2)
        fraca = QColor(Tema.cor("#8a9097"))
        if raiz:
            if mouse:                       # os três pontinhos abrem o menu da pasta
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(Tema.cor("#c9cdd2")))
                for k in range(3):
                    painter.drawEllipse(QPointF(fim - 14 + 5.5 * k, r.center().y()), 1.6, 1.6)
                fim -= 28
            else:
                resumo = self.arvore.bib.pastas.resumo.pedir(caminho)
                if resumo is not None:
                    txt = num(resumo[0], 0)
                    w = fm2.horizontalAdvance(txt) + 14
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(Tema.cor("#2c3035")))
                    painter.drawRoundedRect(QRectF(fim - w, r.center().y() - 9, w, 18), 9, 9)
                    painter.setFont(f2)
                    painter.setPen(fraca)
                    painter.drawText(QRectF(fim - w, r.center().y() - 9, w, 18), Qt.AlignmentFlag.AlignCenter, txt)
                    fim -= w + 8
        painter.setFont(f1)
        painter.setPen(QColor(Tema.cor("#eceef0" if raiz or sel else "#c9cdd2")))
        if raiz:
            painter.drawText(QRectF(x, r.y() + 7, fim - x, fm1.height()), Qt.AlignmentFlag.AlignVCenter,
                             fm1.elidedText(nome, Qt.TextElideMode.ElideRight, int(fim - x)))
            painter.setFont(f2)
            existe = getattr(self.arvore, "sumidas", set())
            painter.setPen(QColor(Tema.cor("#ff7a7a")) if caminho in existe else fraca)
            onde = T("pasta não encontrada") if caminho in existe else os.path.dirname(caminho)
            painter.drawText(QRectF(x, r.y() + 7 + fm1.height() + 1, fim - x, fm2.height()), Qt.AlignmentFlag.AlignVCenter,
                             fm2.elidedText(onde, Qt.TextElideMode.ElideMiddle, int(fim - x)))
        else:
            painter.drawText(QRectF(x, r.y(), fim - x, r.height()), Qt.AlignmentFlag.AlignVCenter,
                             fm1.elidedText(nome, Qt.TextElideMode.ElideRight, int(fim - x)))
        painter.restore()


def icone_pasta_cor(p, x, y, t):
    """Pastinha amarela da árvore."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#c08f27"))
    p.drawRoundedRect(QRectF(x, y + t * 0.12, t * 0.48, t * 0.4), t * 0.1, t * 0.1)
    p.drawRoundedRect(QRectF(x, y + t * 0.22, t, t * 0.5), t * 0.1, t * 0.1)
    p.setBrush(QColor("#ecbf55"))
    p.drawRoundedRect(QRectF(x, y + t * 0.34, t, t * 0.54), t * 0.1, t * 0.1)


class ArvorePastas(QTreeWidget):
    """Árvore de pastas da esquerda: as pastas de dentro também podem ser arrastadas."""

    def __init__(self, bib):
        super().__init__()
        self.bib = bib
        self._e_raiz = bib.e_raiz
        self.sumidas = set()
        self.setDragEnabled(True)
        self.setMouseTracking(True)
        self.setItemDelegate(DelegadoArvore(self))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def drawRow(self, painter, option, index):
        op = QStyleOptionViewItem(option)
        for g in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):     # sem faixa verde ao lado do cartão
            op.palette.setColor(g, QPalette.ColorRole.Highlight, QColor(0, 0, 0, 0))
        super().drawRow(painter, op, index)

    def drawBranches(self, painter, rect, index):
        """Só a setinha, sem fundo."""
        if not self.model().hasChildren(index):
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(Tema.cor("#8a9097")), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
        cx, cy = rect.right() - self.indentation() / 2 + 0.5, rect.center().y() + 0.5
        pts = ((-3.5, -2), (0, 1.8), (3.5, -2)) if self.isExpanded(index) else ((-2, -3.5), (1.8, 0), (-2, 3.5))
        painter.drawPolyline([QPointF(cx + a, cy + b) for a, b in pts])
        painter.restore()

    def mousePressEvent(self, e):
        it = self.itemAt(e.position().toPoint())
        if (it is not None and it.parent() is None and e.button() == Qt.MouseButton.LeftButton
                and e.position().x() > self.visualItemRect(it).right() - 34):
            self.bib._menu_arvore(e.position().toPoint())
            return
        super().mousePressEvent(e)

    def startDrag(self, _acoes):
        it = self.currentItem()
        caminho = it.data(0, Qt.ItemDataRole.UserRole) if it else None
        if not caminho or self._e_raiz(caminho):
            return
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(caminho)])
        drag = QDrag(self)
        drag.setMimeData(md)
        drag.setPixmap(pixmap_pasta([], 64))
        drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction, Qt.DropAction.MoveAction)


class SoltarEmPastas(QObject):
    """Deixa soltar arquivos e pastas em cima da árvore, dos Favoritos e das abas."""

    def __init__(self, area, achar, bib, marcar=None, ao_parar=None):
        super().__init__(area)
        self.area, self.achar, self.bib, self.marcar, self.ao_parar = area, achar, bib, marcar, ao_parar
        self._pos = None
        self._alvo_parado = object()
        self._parado = QTimer(self)       # parar em cima abre a pasta da árvore ou troca de aba
        self._parado.setSingleShot(True)
        self._parado.setInterval(650)
        self._parado.timeout.connect(lambda: self.ao_parar and self._pos is not None and self.ao_parar(self._pos))
        area.setAcceptDrops(True)
        area.installEventFilter(self)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t in (QEvent.Type.DragEnter, QEvent.Type.DragMove):
            caminhos = GradeArquivos._caminhos(ev)
            if not caminhos:
                return False
            self._pos = ev.position().toPoint()
            pasta = self.achar(self._pos)
            if pasta != self._alvo_parado:
                self._alvo_parado = pasta
                self._parado.start()
            mover = GradeArquivos._mover(ev)
            if GradeArquivos._pode(caminhos, pasta, mover):
                ev.setDropAction(Qt.DropAction.MoveAction if mover else Qt.DropAction.CopyAction)
                ev.accept()
                if self.marcar:
                    self.marcar(self._pos)
                texto = T("Mover para “{p}”", p=nome_do_item(pasta)) if mover else T("Copiar para “{p}”", p=nome_do_item(pasta))
                QToolTip.showText(self.area.mapToGlobal(self._pos) + QPoint(18, 18), texto, self.area)
            elif t == QEvent.Type.DragEnter:
                ev.setDropAction(Qt.DropAction.CopyAction)   # entra, mas só solta onde pode
                ev.accept()
            else:
                self._limpar()
                ev.ignore()
            return True
        if t == QEvent.Type.DragLeave:
            self._limpar()
            self._parado.stop()
            self._alvo_parado = object()
            return True
        if t == QEvent.Type.Drop:
            caminhos, pasta = GradeArquivos._caminhos(ev), self.achar(ev.position().toPoint())
            mover = GradeArquivos._mover(ev)
            self._limpar()
            self._parado.stop()
            if not GradeArquivos._pode(caminhos, pasta, mover):
                ev.ignore()
                return True
            ev.setDropAction(Qt.DropAction.CopyAction)
            ev.accept()
            QTimer.singleShot(50, lambda: self.bib.transferir(caminhos, pasta, mover))
            return True
        return False

    def _limpar(self):
        QToolTip.hideText()
        if self.marcar:
            self.marcar(None)


NUMEROS_PAINEL = "①②③④"


class PainelArquivos(QFrame, NavegadorPastas):
    """Uma janela da biblioteca: abas, caminho, busca e a grade de miniaturas."""
    abrir_pedido = Signal(list)
    adicionar_pedido = Signal(list)
    ativado = Signal(object)
    local_mudou = Signal()
    selecao_mudou = Signal()

    def __init__(self, bib, numero):
        super().__init__()
        self.bib = bib
        self.pastas = bib.pastas
        self.mini = bib.mini
        self.numero = numero
        self._raiz = None
        self._ultimo = None          # último lugar mostrado (pra manter a rolagem)
        self._estados = {}           # id da aba -> {"raiz", "atual", "especial", "hist", "fut"}
        self._proximo_id = 0
        self._especial = None        # "recentes" = mostrando os modelos abertos por último
        self._lugar = None           # onde a aba está (para o histórico de voltar/avançar)
        self._navegando = False
        self.ordem = ("nome", False)
        self.setObjectName("painel")

        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 6)
        v.setSpacing(6)

        # título pequeno da janela (só aparece com 2 ou mais janelas)
        self.lb_titulo = QLabel("")
        self.lb_titulo.setObjectName("titulo_painel")
        self.lb_titulo.setTextFormat(Qt.TextFormat.RichText)
        self.lb_titulo.hide()
        v.addWidget(self.lb_titulo)

        # abas e endereço ficam no topo da biblioteca, como no Explorer do Windows 11:
        # o topo mostra o cabeçalho da janela ativa
        self.cabecalho = QWidget()
        self.cabecalho.setObjectName("cab_painel")
        cv = QVBoxLayout(self.cabecalho)
        cv.setContentsMargins(10, 6, 10, 6)
        cv.setSpacing(6)

        # abas
        linha = QHBoxLayout()
        linha.setSpacing(4)
        self.lb_numero = QLabel("")
        self.lb_numero.setObjectName("numero_painel")
        linha.addWidget(self.lb_numero)
        self.abas = QTabBar()
        self.abas.setObjectName("abas_painel")
        self.abas.setTabsClosable(True)
        self.abas.setMovable(True)
        self.abas.setExpanding(False)
        self.abas.setDocumentMode(True)
        self.abas.setDrawBase(False)
        self.abas.setElideMode(Qt.TextElideMode.ElideNone)
        self.abas.setUsesScrollButtons(True)
        self.abas.currentChanged.connect(self._aba_mudou)
        self.abas.tabCloseRequested.connect(self.fechar_aba)
        self.abas.tabBarDoubleClicked.connect(lambda _i: self.bib.maximizar(self))
        self.abas.tabMoved.connect(lambda *_: self.bib.salvar_estado_depois())
        linha.addWidget(self.abas, 0)
        b = QToolButton()
        b.setText("+")
        b.setObjectName("mais_aba")
        b.setToolTip(T("Nova aba (Ctrl+T)"))
        b.clicked.connect(lambda: self.nova_aba())
        linha.addWidget(b)
        linha.addStretch(1)
        self.linha_abas = linha
        cv.addLayout(linha)

        # endereço: voltar, avançar, pasta de cima, caminho, atualizar e busca
        linha = QHBoxLayout()
        linha.setSpacing(4)

        def botao_nav(icone, dica, funcao):
            b = QToolButton()
            b.setObjectName("nav_endereco")
            b.setIcon(icone_mesa(icone))
            b.setIconSize(QSize(18, 18))
            b.setToolTip(dica)
            b.clicked.connect(lambda _=False: funcao())
            linha.addWidget(b)
            return b
        self.b_tras = botao_nav("voltar", T("Voltar") + "  (Alt+←)", self.historico_voltar)
        self.b_frente = botao_nav("avancar", T("Avançar") + "  (Alt+→)", self.historico_avancar)
        self.b_voltar = botao_nav("cima", T("Pasta de cima") + "  (Backspace)", self.voltar)
        linha.addSpacing(4)
        endereco = QFrame()
        endereco.setObjectName("endereco")
        le = QHBoxLayout(endereco)
        le.setContentsMargins(10, 0, 10, 0)
        le.setSpacing(8)
        ic = rotulo_icone("pasta", 16)
        le.addWidget(ic)
        self.lb_caminho = QLabel("")
        self.lb_caminho.setTextFormat(Qt.TextFormat.RichText)
        self.lb_caminho.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.lb_caminho.linkActivated.connect(self._caminho_clicado)
        self.lb_caminho.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        le.addWidget(self.lb_caminho, 1)
        linha.addWidget(endereco, 1)
        botao_nav("atualizar", T("Atualizar") + "  (F5)", lambda: self.carregar())
        self.busca = QLineEdit()
        self.busca.setPlaceholderText(T("Buscar por nome…"))
        self.busca.setClearButtonEnabled(True)
        self.busca.setMinimumWidth(90)
        self.busca.setMaximumWidth(240)
        self.busca.setMaximumWidth(300)
        self.busca.setMinimumHeight(32)
        self.busca.textChanged.connect(self._busca_mudou)
        linha.addWidget(self.busca)
        cv.addLayout(linha)

        # grade
        self.pilha = QStackedWidget()
        vazio = QLabel(T("Nenhuma pasta na biblioteca.\nUse “Adicionar pasta…” para começar."))
        vazio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vazio.setWordWrap(True)
        vazio.setObjectName("nota")
        self.pilha.addWidget(vazio)
        self.lista = GradeArquivos(self)
        self.delegado = DelegadoNome(self.lista)
        self.delegado.renomear.connect(lambda c, n: QTimer.singleShot(0, lambda: self.bib.renomear(c, n)))
        self.lista.setItemDelegate(self.delegado)
        self.lista.itemDoubleClicked.connect(self._duplo_clique)
        self.lista.itemSelectionChanged.connect(lambda: self.selecao_mudou.emit())
        self.lista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self._menu)
        self.pilha.addWidget(self.lista)
        v.addWidget(self.pilha, 1)

        # quantidade, modo e tamanho: escondidos aqui, controlados pelo rodapé da biblioteca
        self.rodape_painel = QWidget()
        self.rodape_painel.hide()
        linha = QHBoxLayout(self.rodape_painel)
        linha.setSpacing(0)
        self.lb_qtd = QLabel("")
        self.lb_qtd.setObjectName("fraco")
        linha.addWidget(self.lb_qtd)
        linha.addStretch(1)
        self.grupo_modo = QButtonGroup(self)
        for i, (texto, dica) in enumerate(((T("Miniaturas"), T("Mostrar como miniaturas")),
                                           (T("Lista"), T("Mostrar como lista")))):
            b = QToolButton()
            b.setText(texto)
            b.setToolTip(dica)
            b.setCheckable(True)
            b.setObjectName("segmento_esq" if i == 0 else "segmento_dir")
            self.grupo_modo.addButton(b, i)
            linha.addWidget(b)
        self.grupo_modo.button(0).setChecked(True)
        self.grupo_modo.idClicked.connect(lambda _i: self._aplicar_visual())
        linha.addSpacing(10)
        self.sl_tam = QSlider(Qt.Orientation.Horizontal)
        self.sl_tam.setRange(48, 256)
        self.sl_tam.setSingleStep(16)
        self.sl_tam.setPageStep(32)
        self.sl_tam.setValue(128)
        self.sl_tam.setFixedWidth(110)
        self.sl_tam.valueChanged.connect(lambda _v: self._aplicar_visual())
        linha.addWidget(self.sl_tam)
        v.addWidget(self.rodape_painel)

        self._iniciar_navegacao()
        self._ligar_atalhos_voltar()
        for w in (self.busca, self.abas):
            w.installEventFilter(self)
        SoltarEmPastas(self.abas, self._pasta_da_aba, self.bib, None,
                       lambda pos: self.abas.tabAt(pos) >= 0 and self.abas.setCurrentIndex(self.abas.tabAt(pos)))
        self.mini.pronta.connect(self._miniatura_chegou)
        self._aplicar_visual(salvar=False)

    def _pasta_da_aba(self, pos):
        i = self.abas.tabAt(pos)
        est = self._estado_aba(i) if i >= 0 else None
        return est["atual"] if est and not est.get("especial") else None

    def _itens_mudaram(self):
        if self is self.bib.ativo:
            self.bib._atualizar_status()
        self._marcar_itens()

    def _mostrar_quantidade(self, n):
        extra = " " + T("(limite de {n})", n=num(self.MAX_ARQUIVOS, 0)) if n >= self.MAX_ARQUIVOS else ""
        self.lb_qtd.setText(T("Modelos: {n}", n=num(n, 0)) + extra)

    # ---- visual ----
    def _aplicar_visual(self, salvar=True):
        tam = self.sl_tam.value()
        lista = self.grupo_modo.checkedId() == 1
        self.lista.setViewMode(QListView.ViewMode.ListMode if lista else QListView.ViewMode.IconMode)
        self.lista.setMovement(QListView.Movement.Static)
        self.lista.setResizeMode(QListView.ResizeMode.Adjust)
        self.lista.setUniformItemSizes(True)
        # o Qt desliga o arrastar quando os itens ficam parados na grade (Static): liga de novo
        self.lista.setDragEnabled(True)
        self.lista.setAcceptDrops(True)
        self.lista.viewport().setAcceptDrops(True)
        if lista:
            icone = max(26, tam // 3)
            self.lista.setWrapping(False)
            self.lista.setWordWrap(False)
            self.lista.definir_grade(None)
            self.lista.setSpacing(1)
            self.lista.setIconSize(QSize(icone, icone))
        else:
            self.lista.setWrapping(True)
            self.lista.setWordWrap(True)
            self.lista.setSpacing(0)
            self.lista.setIconSize(QSize(tam, tam))
            self.lista.definir_grade(QSize(max(tam + 36, 124), tam + 82))
        if hasattr(self, "_timer_visiveis"):
            self._timer_visiveis.start()
        self.sl_tam.setToolTip(T("Tamanho das miniaturas (Ctrl + roda do mouse)") + f"  ·  {tam} px")
        if salvar:
            self.bib.salvar_estado_depois()
        self.bib.visual_mudou(self)

    def definir_ativo(self, sim, borda):
        self.setProperty("ativo", bool(sim and borda))
        self.style().unpolish(self)
        self.style().polish(self)

    def definir_numero(self, total):
        self.lb_numero.setText(NUMEROS_PAINEL[self.numero])
        self.lb_numero.setVisible(total > 1)
        self.lb_titulo.setVisible(total > 1)
        self._atualizar_titulo()

    def _atualizar_titulo(self):
        i = self.abas.currentIndex()
        texto = self.abas.tabText(i) if i >= 0 else ""
        self.lb_titulo.setText(f"<span style='color:{COR_DESTAQUE}; font-weight:bold'>"
                               f"{NUMEROS_PAINEL[self.numero]}</span>&nbsp;&nbsp;{html.escape(texto)}")

    def eventFilter(self, obj, ev):
        tipo = ev.type()
        if tipo in (QEvent.Type.MouseButtonPress, QEvent.Type.FocusIn):
            self.ativado.emit(self)
        if (tipo == QEvent.Type.Wheel and obj is self.lista.viewport()
                and ev.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.sl_tam.setValue(self.sl_tam.value() + (16 if ev.angleDelta().y() > 0 else -16))
            return True
        if (tipo == QEvent.Type.KeyPress and obj is self.lista and ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and self.lista.state() != QAbstractItemView.State.EditingState):
            it = self.lista.currentItem()
            if it is not None:
                self._duplo_clique(it)
                return True
        return self._filtro_voltar(obj, ev) or super().eventFilter(obj, ev)

    # ---- abas ----
    def raiz_escolhida(self):
        return self._raiz

    def nova_aba(self, raiz=False, atual=None, ativar=True, especial=None):
        if raiz is False:   # sem pedido: abre no mesmo lugar da aba atual
            raiz, atual, especial = self._raiz, self.atual, self._especial
        ident = self._proximo_id
        self._proximo_id += 1
        self._estados[ident] = {"raiz": raiz, "atual": atual if atual else raiz, "especial": especial,
                                "hist": [], "fut": []}
        self.abas.blockSignals(True)
        i = self.abas.addTab("")
        self.abas.setTabData(i, ident)
        self.abas.blockSignals(False)
        self._titulo_aba(i)
        if ativar or self.abas.count() == 1:
            if self.abas.currentIndex() == i:
                self._aba_mudou(i)
            else:
                self.abas.setCurrentIndex(i)
        self.bib.salvar_estado_depois()

    def fechar_aba(self, i):
        if self.abas.count() <= 1 or i < 0:
            return
        ident = self.abas.tabData(i)
        self.abas.removeTab(i)
        self._estados.pop(ident, None)
        self.bib.salvar_estado_depois()

    def fechar_aba_atual(self):
        self.fechar_aba(self.abas.currentIndex())

    def _estado_aba(self, i):
        return self._estados.get(self.abas.tabData(i))

    def _aba_mudou(self, i):
        est = self._estado_aba(i) if i >= 0 else None
        if est is None:
            return
        self._raiz, self.atual, self._especial = est["raiz"], est["atual"], est.get("especial")
        self.busca.blockSignals(True)
        self.busca.clear()
        self.busca.blockSignals(False)
        self._lugar = None   # trocar de aba não entra no histórico
        self.carregar()
        self.bib.salvar_estado_depois()

    def _sincronizar_aba(self):
        i = self.abas.currentIndex()
        est = self._estado_aba(i) if i >= 0 else None
        if est is not None:
            est["raiz"], est["atual"], est["especial"] = self._raiz, self.atual, self._especial
            self._titulo_aba(i)

    def _titulo_aba(self, i):
        est = self._estado_aba(i)
        a = est["atual"] if est else None
        if est and est.get("especial") == "recentes":
            self.abas.setTabText(i, T("Recentes"))
            self.abas.setTabToolTip(i, "")
        else:
            nome = nome_do_item(a) if a else T("Todas as pastas")
            self.abas.setTabText(i, nome if len(nome) <= 26 else nome[:24].rstrip() + "…")
            self.abas.setTabToolTip(i, a or "")
        if i == self.abas.currentIndex():
            self._atualizar_titulo()

    # ---- histórico (voltar / avançar), recentes e endereço ----
    def entrar(self, pasta):
        self._especial = None
        NavegadorPastas.entrar(self, pasta)

    def voltar(self):
        if not self._especial:
            NavegadorPastas.voltar(self)

    def abrir_local(self, raiz, atual, nova_aba=False):
        """Abre uma pasta (ou "Todas as pastas", com raiz e atual None) nesta janela ou numa aba nova."""
        if nova_aba:
            self.nova_aba(raiz, atual)
            return
        self._raiz = raiz
        self.entrar(atual)
        self.bib.salvar_estado_depois()

    def mostrar_recentes(self, nova_aba=False):
        if nova_aba:
            self.nova_aba(self._raiz, self.atual, especial="recentes")
            return
        self._especial = "recentes"
        self.busca.blockSignals(True)
        self.busca.clear()
        self.busca.blockSignals(False)
        self.carregar()
        self.bib.salvar_estado_depois()

    def _recentes(self):
        return self.bib.recentes()

    def _historico(self):
        est = self._estado_aba(self.abas.currentIndex())
        if est is None:
            return None
        est.setdefault("hist", [])
        est.setdefault("fut", [])
        return est

    def _ir_lugar(self, lugar):
        self._raiz, self.atual, self._especial = lugar
        if self._raiz is not None and self._raiz not in self.pastas.lista:
            self._raiz = None
        self.busca.blockSignals(True)
        self.busca.clear()
        self.busca.blockSignals(False)
        self._navegando = True
        self.carregar()

    def historico_voltar(self):
        est = self._historico()
        if est and est["hist"]:
            est["fut"].append((self._raiz, self.atual, self._especial))
            self._ir_lugar(est["hist"].pop())

    def historico_avancar(self):
        est = self._historico()
        if est and est["fut"]:
            est["hist"].append((self._raiz, self.atual, self._especial))
            self._ir_lugar(est["fut"].pop())

    def _anotar_historico(self):
        novo = (self._raiz, self.atual, self._especial)
        est = self._historico()
        if est is not None and self._lugar is not None and novo != self._lugar and not self._navegando:
            est["hist"].append(self._lugar)
            del est["hist"][:-50]
            est["fut"].clear()
        self._lugar = novo
        self._navegando = False
        self.b_tras.setEnabled(bool(est and est["hist"]))
        self.b_frente.setEnabled(bool(est and est["fut"]))

    def _atualizar_botao_voltar(self):
        self.b_voltar.setEnabled(not self._especial and self.pode_voltar() and not self._em_busca)

    def _caminho_html(self):
        if self._especial == "recentes" and not self._em_busca:
            return f"<b>{T('Recentes')}</b>"
        return NavegadorPastas._caminho_html(self)

    def _filtro_voltar(self, obj, ev):
        if ev.type() == QEvent.Type.MouseButtonPress:
            if ev.button() == Qt.MouseButton.BackButton:
                self.historico_voltar()
                return True
            if ev.button() == Qt.MouseButton.ForwardButton:
                self.historico_avancar()
                return True
        return NavegadorPastas._filtro_voltar(self, obj, ev)

    def ir_para(self, raiz, nova_aba=False):
        if nova_aba:
            self.nova_aba(raiz, raiz)
            return
        self.abrir_local(raiz, raiz)

    def caminho_mudou(self, antigo, novo):
        """Uma pasta aberta numa aba foi renomeada ou movida: a aba acompanha."""
        mudou_atual = False
        for i in range(self.abas.count()):
            est = self._estado_aba(i)
            if est and est["atual"] and dentro_de(est["atual"], antigo):
                rel = os.path.relpath(est["atual"], antigo)
                est["atual"] = novo if rel == "." else os.path.join(novo, rel)
                self._titulo_aba(i)
                if i == self.abas.currentIndex():
                    mudou_atual = True
        if mudou_atual:
            self.atual = self._estado_aba(self.abas.currentIndex())["atual"]

    def raizes_mudaram(self):
        """Uma pasta saiu da biblioteca: as abas que estavam nela voltam pro começo."""
        for i in range(self.abas.count()):
            est = self._estado_aba(i)
            if est and est["raiz"] is not None and est["raiz"] not in self.pastas.lista:
                est["raiz"], est["atual"] = None, None
                self._titulo_aba(i)
        est = self._estado_aba(self.abas.currentIndex())
        if est:
            self._raiz, self.atual = est["raiz"], est["atual"]
        if self.atual and not self.raiz_de(self.atual):
            self._raiz, self.atual = None, None

    def estado(self):
        abas = [{k: e.get(k) for k in ("raiz", "atual", "especial")}
                for e in (self._estado_aba(i) for i in range(self.abas.count())) if e]
        return {"abas": abas, "aba": self.abas.currentIndex(), "ordem": list(self.ordem),
                "modo": "lista" if self.grupo_modo.checkedId() == 1 else "miniaturas", "tam": self.sl_tam.value()}

    def restaurar(self, est, padrao):
        est = est if isinstance(est, dict) else {}
        self.grupo_modo.button(1 if est.get("modo") == "lista" else 0).setChecked(True)
        self.sl_tam.blockSignals(True)
        try:
            self.sl_tam.setValue(int(est.get("tam", 128)))
        except (TypeError, ValueError):
            pass
        self.sl_tam.blockSignals(False)
        ordem = est.get("ordem")
        if (isinstance(ordem, list) and len(ordem) == 2 and ordem[0] in ("nome", "data", "tamanho", "tipo")):
            self.ordem = (ordem[0], bool(ordem[1]))
        self._aplicar_visual(salvar=False)
        for a in est.get("abas") or []:
            if not isinstance(a, dict):
                continue
            raiz = a.get("raiz") if a.get("raiz") in self.pastas.lista else None
            atual = a.get("atual") if isinstance(a.get("atual"), str) else None
            if atual and (not os.path.isdir(atual) or not self.raiz_de(atual) or
                          (raiz and not dentro_de(atual, raiz))):
                atual = raiz
            self.nova_aba(raiz, atual, ativar=False, especial="recentes" if a.get("especial") == "recentes" else None)
        if self.abas.count() == 0:
            self.nova_aba(padrao, padrao)
        i = est.get("aba", 0)
        if isinstance(i, int) and 0 <= i < self.abas.count():
            self.abas.setCurrentIndex(i)

    # ---- carregar ----
    def carregar(self, selecionar=None):
        if not self.bib.carregada:
            self._sincronizar_aba()
            return
        lugar = (self.atual, self.busca.text())
        rolagem = self.lista.verticalScrollBar().value() if lugar == self._ultimo else 0
        if not self.pastas.lista:
            self.lista.clear()
            self.itens, self.pastas_itens = {}, {}
            self.pilha.setCurrentIndex(0)
            self.lb_qtd.setText("")
            self.lb_caminho.setText("")
            self.b_voltar.setEnabled(False)
        else:
            self.pilha.setCurrentIndex(1)
            n = self._preencher()
            self._marcar_itens()
            self._atualizar_botao_voltar()
            self.lb_caminho.setText(self._caminho_html())
            extra = " " + T("(limite de {n})", n=num(self.MAX_ARQUIVOS, 0)) if n >= self.MAX_ARQUIVOS else ""
            self.lb_qtd.setText(T("Modelos: {n}", n=num(n, 0)) + extra if (self._em_busca or n) else "")
        self._sincronizar_aba()
        self._anotar_historico()
        self._ultimo = (self.atual, self.busca.text())
        if selecionar:
            self.selecionar(selecionar)
        elif rolagem:
            barra = self.lista.verticalScrollBar()
            QTimer.singleShot(0, lambda: barra.setValue(rolagem))
        self.local_mudou.emit()
        self.selecao_mudou.emit()

    def _marcar_itens(self):
        """Pastas cadastradas não podem ser arrastadas nem renomeadas; o resto pode."""
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            f = it.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled
            if self.bib.e_raiz(it.data(Qt.ItemDataRole.UserRole)):
                f &= ~(Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsDragEnabled)
            it.setFlags(f)

    def _item_de(self, caminho):
        alvo = _norm(caminho)
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            c = it.data(Qt.ItemDataRole.UserRole)
            if c and _norm(c) == alvo:
                return it
        return None

    def selecionar(self, caminhos):
        itens = [it for it in (self._item_de(c) for c in caminhos) if it is not None]
        if not itens:
            return
        self.lista.clearSelection()
        self.lista.setCurrentItem(itens[0])
        for it in itens:
            it.setSelected(True)
        self.lista.scrollToItem(itens[0])

    def editar(self, caminho):
        it = self._item_de(caminho)
        if it is not None and it.flags() & Qt.ItemFlag.ItemIsEditable:
            self.lista.setFocus()
            self.selecionar([caminho])
            self.lista.editItem(it)

    def selecionados(self):
        return [i.data(Qt.ItemDataRole.UserRole) for i in self.lista.selectedItems() if i.data(Qt.ItemDataRole.UserRole)]

    def pasta_destino(self):
        """A pasta aberta (onde caem "Colar", "Nova pasta" e o que se solta no vazio)."""
        if self.atual and not self._em_busca and not self._especial and os.path.isdir(self.atual):
            return self.atual
        return None

    def _menu(self, pos):
        self.ativado.emit(self)
        it = self.lista.itemAt(pos)
        if it is None:
            self.lista.clearSelection()
            self.bib.menu_vazio(self)
            return
        if not it.isSelected():
            self.lista.clearSelection()
            self.lista.setCurrentItem(it)
            it.setSelected(True)
        self.bib.menu_itens(self, self.selecionados())


def _icone_mesa(nome, cor="#e6e6e6"):
    """Ícones da barra de ferramentas da mesa (desenhados aqui, sem arquivos de imagem)."""
    escala = 2
    pm = QPixmap(20 * escala, 20 * escala)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(escala)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    caneta = QPen(QColor(cor), 1.7)
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(caneta)
    p.setBrush(Qt.BrushStyle.NoBrush)

    def linha(x1, y1, x2, y2):
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def ponta(x, y, dx, dy, t=3.2):   # ponta de seta em (x, y) apontando para (dx, dy)
        n = math.hypot(dx, dy) or 1
        dx, dy = dx / n, dy / n
        linha(x, y, x - t * dx + t * 0.8 * dy, y - t * dy - t * 0.8 * dx)
        linha(x, y, x - t * dx - t * 0.8 * dy, y - t * dy + t * 0.8 * dx)

    if nome == "mover":
        linha(10, 2.5, 10, 17.5)
        linha(2.5, 10, 17.5, 10)
        for x, y, dx, dy in ((10, 2.5, 0, -1), (10, 17.5, 0, 1), (2.5, 10, -1, 0), (17.5, 10, 1, 0)):
            ponta(x, y, dx, dy, 2.8)
    elif nome == "girar":
        p.drawArc(QRectF(3.5, 3.5, 13, 13), 60 * 16, 280 * 16)
        ponta(13.3, 4.4, 1, 0.55)
    elif nome == "escala":
        p.drawRect(QRectF(3, 9, 8, 8))
        linha(9, 11, 16.5, 3.5)
        ponta(16.5, 3.5, 1, -1, 3.4)
    elif nome == "medir":
        p.save()
        p.translate(10, 10)
        p.rotate(-40)
        p.drawRoundedRect(QRectF(-8.5, -3.3, 17, 6.6), 1.2, 1.2)
        for i, x in enumerate((-5.5, -3, -0.5, 2, 4.5)):
            linha(x, -3.3, x, -3.3 + (3 if i % 2 == 0 else 1.8))
        p.restore()
    elif nome == "90":
        p.drawArc(QRectF(2.5, 2.5, 15, 15), 90 * 16, -270 * 16)
        ponta(10, 2.5, -1, 0, 2.8)
        f = QFont()
        f.setPixelSize(7)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(2.5, 2.5, 15, 15), Qt.AlignmentFlag.AlignCenter, "90")
    elif nome == "centro":
        p.drawEllipse(QRectF(5, 5, 10, 10))
        for x1, y1, x2, y2 in ((10, 1.5, 10, 5), (10, 15, 10, 18.5), (1.5, 10, 5, 10), (15, 10, 18.5, 10)):
            linha(x1, y1, x2, y2)
        p.setBrush(QColor(cor))
        p.drawEllipse(QRectF(8.6, 8.6, 2.8, 2.8))
    elif nome == "separar":
        p.drawRoundedRect(QRectF(2, 6, 6.5, 8), 1.2, 1.2)
        p.drawRoundedRect(QRectF(11.5, 6, 6.5, 8), 1.2, 1.2)
        linha(10, 2, 10, 4.5)
        linha(10, 15.5, 10, 18)
    elif nome == "juntar":
        p.drawRoundedRect(QRectF(3, 5, 14, 10), 1.5, 1.5)
        linha(10, 5, 10, 15)
        linha(6, 10, 8.3, 10)
        ponta(8.3, 10, 1, 0, 2.2)
        linha(14, 10, 11.7, 10)
        ponta(11.7, 10, -1, 0, 2.2)
    elif nome == "face":
        caminho = QPainterPath()
        caminho.moveTo(4, 7)
        caminho.lineTo(10, 3.5)
        caminho.lineTo(16, 7)
        caminho.lineTo(10, 10.5)
        caminho.closeSubpath()
        p.drawPath(caminho)
        linha(10, 10.5, 10, 13)
        ponta(10, 13, 0, 1, 2.4)
        linha(2.5, 17, 17.5, 17)
    elif nome == "organizar":
        for x, y in ((3, 3), (11, 3), (3, 11), (11, 11)):
            p.drawRoundedRect(QRectF(x, y, 6, 6), 1.2, 1.2)
    elif nome in ("voltar", "avancar", "cima"):
        if nome == "voltar":
            linha(16, 10, 4, 10); ponta(4, 10, -1, 0, 4)
        elif nome == "avancar":
            linha(4, 10, 16, 10); ponta(16, 10, 1, 0, 4)
        else:
            linha(10, 17, 10, 4); ponta(10, 4, 0, -1, 4)
    elif nome == "atualizar":
        p.drawArc(QRectF(3.5, 3.5, 13, 13), 30 * 16, 300 * 16)
        ponta(16.2, 6.2, 0.5, 1, 3)
    elif nome == "recortar":
        p.drawEllipse(QRectF(2.5, 12, 5, 5))
        p.drawEllipse(QRectF(12.5, 12, 5, 5))
        linha(6.5, 12.5, 15, 2.5)
        linha(13.5, 12.5, 5, 2.5)
    elif nome == "copiar":
        p.drawRoundedRect(QRectF(7, 7, 10, 10.5), 1.8, 1.8)
        caminho = QPainterPath(QPointF(13, 7))
        caminho.lineTo(13, 4.2)
        caminho.quadTo(13, 3, 11.8, 3)
        caminho.lineTo(4.2, 3)
        caminho.quadTo(3, 3, 3, 4.2)
        caminho.lineTo(3, 12)
        caminho.quadTo(3, 13.2, 4.2, 13.2)
        caminho.lineTo(7, 13.2)
        p.drawPath(caminho)
    elif nome == "colar":
        p.drawRoundedRect(QRectF(4, 4, 12, 14), 1.8, 1.8)
        p.drawRoundedRect(QRectF(7.5, 2.5, 5, 3), 1, 1)
        linha(7.5, 10, 12.5, 10)
        linha(7.5, 13.5, 11, 13.5)
    elif nome == "renomear":
        caminho = QPainterPath(QPointF(3.5, 16.5))
        caminho.lineTo(3.5, 13)
        caminho.lineTo(12.5, 4)
        caminho.lineTo(16, 7.5)
        caminho.lineTo(7, 16.5)
        caminho.closeSubpath()
        p.drawPath(caminho)
        linha(10.5, 6, 14, 9.5)
    elif nome == "excluir":
        linha(3, 5.5, 17, 5.5)
        linha(8, 5.5, 8, 3)
        linha(8, 3, 12, 3)
        linha(12, 3, 12, 5.5)
        caminho = QPainterPath(QPointF(5, 5.5))
        caminho.lineTo(6, 17)
        caminho.lineTo(14, 17)
        caminho.lineTo(15, 5.5)
        p.drawPath(caminho)
        linha(8.6, 9, 8.8, 14)
        linha(11.4, 9, 11.2, 14)
    elif nome == "ordenar":
        linha(5.5, 3, 5.5, 17); ponta(5.5, 17, 0, 1, 3)
        linha(10, 5, 17, 5)
        linha(10, 10, 15, 10)
        linha(10, 15, 13, 15)
    elif nome == "exibir":
        for x, y in ((3, 3), (11, 3), (3, 11), (11, 11)):
            p.drawRoundedRect(QRectF(x, y, 6, 6), 1.2, 1.2)
    elif nome == "lista":
        for y in (5, 10, 15):
            p.drawEllipse(QPointF(4, y), 0.7, 0.7)
            linha(7.5, y, 17, y)
    elif nome == "fechar":
        linha(5, 5, 15, 15)
        linha(15, 5, 5, 15)
    elif nome in ("recolher", "expandir"):
        x = 0 if nome == "recolher" else 1
        p.drawRoundedRect(QRectF(2.5, 3.5, 15, 13), 2.5, 2.5)
        linha(12.5, 3.5, 12.5, 16.5)
        pts = ((6, 7), (9, 10), (6, 13)) if not x else ((9, 7), (6, 10), (9, 13))
        linha(*pts[0], *pts[1])
        linha(*pts[1], *pts[2])
    elif nome == "ajuda":
        p.drawEllipse(QRectF(2.5, 2.5, 15, 15))
        linha(10, 9, 10, 14)
        p.drawEllipse(QPointF(10, 6.2), 0.6, 0.6)
    elif nome == "janela":
        p.drawRoundedRect(QRectF(2.5, 3.5, 15, 13), 2, 2)
        linha(2.5, 7.5, 17.5, 7.5)
    elif nome == "salvar":
        p.drawRoundedRect(QRectF(3, 3, 14, 14), 2, 2)
        p.drawRect(QRectF(6.5, 3, 7, 4.5))
        p.drawRect(QRectF(5.8, 11, 8.4, 6))
    elif nome == "detalhes":
        p.drawRoundedRect(QRectF(2.5, 3.5, 15, 13), 2, 2)
        linha(11.5, 3.5, 11.5, 16.5)
        linha(13.5, 7, 15.5, 7)
        linha(13.5, 10, 15.5, 10)
    elif nome == "mais":
        linha(10, 4, 10, 16)
        linha(4, 10, 16, 10)
    elif nome == "relogio":
        p.drawEllipse(QRectF(2.5, 2.5, 15, 15))
        linha(10, 6, 10, 10)
        linha(10, 10, 13, 12)
    elif nome == "estrela":
        caminho = QPainterPath()
        for i in range(10):
            r = 7.5 if i % 2 == 0 else 3.2
            a = math.radians(-90 + i * 36)
            pt = QPointF(10 + r * math.cos(a), 10.5 + r * math.sin(a))
            if i == 0:
                caminho.moveTo(pt)
            else:
                caminho.lineTo(pt)
        caminho.closeSubpath()
        p.setBrush(QColor(cor))
        p.drawPath(caminho)
    elif nome == "pasta":
        caminho = QPainterPath(QPointF(2.5, 5))
        caminho.lineTo(8, 5)
        caminho.lineTo(9.8, 7)
        caminho.lineTo(17.5, 7)
        caminho.lineTo(17.5, 16)
        caminho.lineTo(2.5, 16)
        caminho.closeSubpath()
        p.drawPath(caminho)
    elif nome == "cubo":
        caminho = QPainterPath(QPointF(10, 2.5))
        for x, y in ((17, 6.3), (17, 13.7), (10, 17.5), (3, 13.7), (3, 6.3)):
            caminho.lineTo(x, y)
        caminho.closeSubpath()
        p.drawPath(caminho)
        linha(10, 10, 17, 6.3)
        linha(10, 10, 3, 6.3)
        linha(10, 10, 10, 17.5)
    elif nome == "camadas":
        caminho = QPainterPath(QPointF(10, 3))
        caminho.lineTo(17.5, 7)
        caminho.lineTo(10, 11)
        caminho.lineTo(2.5, 7)
        caminho.closeSubpath()
        p.drawPath(caminho)
        for y in (10.5, 14):
            linha(2.5, y, 10, y + 4)
            linha(10, y + 4, 17.5, y)
    elif nome == "paleta":
        p.drawEllipse(QRectF(2.5, 2.5, 15, 15))
        p.setBrush(QColor(cor))
        for x, y in ((6.8, 8.5), (10, 6), (13.2, 8.5)):
            p.drawEllipse(QPointF(x, y), 1.3, 1.3)
    elif nome == "engrenagem":
        p.drawEllipse(QRectF(7, 7, 6, 6))
        for i in range(8):
            a = math.radians(i * 45)
            linha(10 + 5.2 * math.cos(a), 10 + 5.2 * math.sin(a), 10 + 8 * math.cos(a), 10 + 8 * math.sin(a))
        p.drawEllipse(QRectF(4.8, 4.8, 10.4, 10.4))
    elif nome in ("desfazer", "refazer"):
        if nome == "refazer":
            p.translate(20, 0)
            p.scale(-1, 1)
        caminho = QPainterPath(QPointF(4, 8))
        caminho.lineTo(12, 8)
        caminho.cubicTo(QPointF(18.5, 8), QPointF(18.5, 16.5), QPointF(12, 16.5))
        caminho.lineTo(8, 16.5)
        p.drawPath(caminho)
        ponta(4, 8, -1, 0, 3.2)
    p.end()
    return pm


_ICONES = {}      # nome -> QIcon do tema atual
_NOMES_ICONES = {}   # cacheKey -> nome (para trocar todos quando o tema muda)


def icone_mesa(nome):
    if nome not in _ICONES:
        ic = QIcon()
        ic.addPixmap(_icone_mesa(nome, Tema.cor("#e6e6e6")), QIcon.Mode.Normal)
        chave = nome.endswith("_chave")       # mesma figura, mas acesa sobre o verde
        if chave:
            ic = QIcon()
            ic.addPixmap(_icone_mesa(nome[:-6], Tema.cor("#c9cdd2")), QIcon.Mode.Normal)
        ic.addPixmap(_icone_mesa(nome.removesuffix("_chave"),
                                 "#ffffff" if chave or not Tema.claro or nome in ICONES_FERRAMENTA else "#00776a"),
                     QIcon.Mode.Normal, QIcon.State.On)
        ic.addPixmap(_icone_mesa(nome.removesuffix("_chave"), Tema.cor("#5c6066")), QIcon.Mode.Disabled)
        _ICONES[nome] = ic
        _NOMES_ICONES[ic.cacheKey()] = nome
    return _ICONES[nome]


ICONES_FERRAMENTA = {"mover", "girar", "escala", "medir", "face", "exibir", "lista"}   # ligados ficam sobre o verde


def renovar_icones():
    """O tema mudou: redesenha os ícones de todos os botões, menus e pastas."""
    _ICONES.clear()
    for w in QApplication.allWidgets():
        alvos = list(w.actions())
        if isinstance(w, QAbstractButton):
            alvos.append(w)
        if isinstance(w, QTreeWidget):
            it = QTreeWidgetItemIterator(w)
            while it.value():
                nome = _NOMES_ICONES.get(it.value().icon(0).cacheKey())
                if nome:
                    it.value().setIcon(0, icone_mesa(nome))
                it += 1
        for a in alvos:
            nome = _NOMES_ICONES.get(a.icon().cacheKey())
            if nome and nome.startswith("janelas_"):
                a.setIcon(_icone_layout(int(nome[8:])))
            elif nome:
                a.setIcon(icone_mesa(nome))
        nome = w.property("icone")
        if isinstance(w, QLabel) and nome:
            t = w.property("icone_tam")
            w.setPixmap(icone_mesa(nome).pixmap(t, t))


def rotulo_icone(nome, tam):
    lb = QLabel()
    lb.setProperty("icone", nome)
    lb.setProperty("icone_tam", tam)
    lb.setPixmap(icone_mesa(nome).pixmap(tam, tam))
    return lb


def _icone_layout(n):
    """Desenhinho dos botões 1, 2, 3 e 4 janelas."""
    w, h = 26, 18
    pm = QPixmap(w, h)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(Tema.cor("#e6e6e6")), 1.4))
    p.setBrush(QColor(20, 24, 28, 28) if Tema.claro else QColor(255, 255, 255, 40))
    partes = {1: [(0, 0, 1, 1)], 2: [(0, 0, .5, 1), (.5, 0, .5, 1)],
              3: [(0, 0, .5, 1), (.5, 0, .5, .5), (.5, .5, .5, .5)],
              4: [(0, 0, .5, .5), (.5, 0, .5, .5), (0, .5, .5, .5), (.5, .5, .5, .5)]}[n]
    for x, y, lw, lh in partes:
        p.drawRoundedRect(QRectF(1 + x * (w - 2) + 1, 1 + y * (h - 2) + 1, lw * (w - 2) - 2, lh * (h - 2) - 2), 2, 2)
    p.end()
    ic = QIcon(pm)
    _NOMES_ICONES[ic.cacheKey()] = f"janelas_{n}"
    return ic


class Biblioteca(QWidget):
    """
    Tela Biblioteca, estilo Explorer: pastas cadastradas à esquerda, de 1 a 4 janelas com abas no meio
    (copiar, mover, renomear, excluir, arrastar entre elas) e os detalhes do que está selecionado à direita.
    """
    abrir_pedido = Signal(list)
    adicionar_pedido = Signal(list)
    config_pedida = Signal()
    cache_mudou = Signal(str)
    tamanho_mudou = Signal(int)
    MAX_PAINEIS = 4
    MAX_DESFAZER = 30

    def __init__(self, pastas, miniaturas):
        super().__init__()
        self.pastas = pastas
        self.mini = miniaturas
        self.carregada = False
        self.paineis = []
        self.ativo = None
        self.n = 1
        self._maximizado = None
        self._divisoria = None
        self._detalhe = None
        self._detalhe_exemplos = set()
        self._escolher = None
        self.historico = []
        self._timer_salvar = QTimer(self)
        self._timer_salvar.setSingleShot(True)
        self._timer_salvar.setInterval(600)
        self._timer_salvar.timeout.connect(self.salvar_estado)
        self._timer_detalhes = QTimer(self)
        self._timer_detalhes.setSingleShot(True)
        self._timer_detalhes.setInterval(120)
        self._timer_detalhes.timeout.connect(self._mostrar_detalhes)
        self._montar()
        self._restaurar_estado()
        self.mini.pronta.connect(self._miniatura_pronta)
        self.mini.cor_mudou.connect(self._timer_detalhes.start)
        self.pastas.resumo.pronto.connect(lambda _p: self.arvore.viewport().update())
        self.pastas.resumo.pronto.connect(
            lambda p: self._timer_detalhes.start() if p in getattr(self, "_detalhe_pastas", ()) else None)
        self.mini.cache_limpo.connect(self._cache_limpo)
        self.pastas.mudaram.connect(self._pastas_mudaram)
        QApplication.clipboard().dataChanged.connect(self._atualizar_botoes)
        self._preencher_pastas()
        self._atalhos()

    # ================= montagem =================
    def _montar(self):
        externo = QVBoxLayout(self)
        externo.setContentsMargins(0, 0, 0, 0)
        externo.setSpacing(0)
        # topo de ponta a ponta (como no Explorer do 11): abas e endereço da janela ativa
        self.topo = QFrame()
        self.topo.setObjectName("topo_bib")
        tl = QVBoxLayout(self.topo)
        tl.setContentsMargins(0, 0, 0, 0)
        self.pilha_topo = QStackedWidget()
        tl.addWidget(self.pilha_topo)
        externo.addWidget(self.topo)
        self._barra_topo = QVBoxLayout()   # recebe a barra de comandos logo abaixo
        self._barra_topo.setContentsMargins(0, 0, 0, 0)
        externo.addLayout(self._barra_topo)
        lay = QHBoxLayout()
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        externo.addLayout(lay, 1)

        # --- painel de navegação (esquerda) ---
        nav = QFrame()
        nav.setObjectName("nav_bib")
        nav.setFixedWidth(272)
        v = QVBoxLayout(nav)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(2)
        self.b_recentes = QPushButton(T("Recentes"))
        self.b_recentes.setObjectName("item_nav")
        self.b_recentes.setIcon(icone_mesa("relogio"))
        self.b_recentes.setToolTip(T("Modelos abertos por último (Ctrl + clique: em nova aba)"))
        self.b_recentes.clicked.connect(self._clique_recentes)
        v.addWidget(self.b_recentes)
        self.b_todas = QPushButton(T("Todas as pastas"))
        self.b_todas.setObjectName("item_nav")
        self.b_todas.setIcon(icone_mesa("exibir"))
        self.b_todas.clicked.connect(lambda: self._abrir_caminho(None, raiz_item=True))
        v.addWidget(self.b_todas)

        self.lb_favoritos = QLabel(T("Favoritos").upper())
        self.lb_favoritos.setObjectName("secao_nav")
        v.addWidget(self.lb_favoritos)
        self.lista_favoritos = QListWidget()
        self.lista_favoritos.setObjectName("lista_nav")
        self.lista_favoritos.setFrameShape(QFrame.Shape.NoFrame)
        self.lista_favoritos.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lista_favoritos.itemClicked.connect(lambda it: self._abrir_caminho(it.data(Qt.ItemDataRole.UserRole)))
        self.lista_favoritos.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista_favoritos.customContextMenuRequested.connect(self._menu_favorito)
        self.lista_favoritos.viewport().installEventFilter(self)
        v.addWidget(self.lista_favoritos)
        self.lb_sem_favoritos = QLabel(T("Botão direito numa pasta → Fixar em Favoritos"))
        self.lb_sem_favoritos.setObjectName("fraco")
        self.lb_sem_favoritos.setWordWrap(True)
        self.lb_sem_favoritos.setContentsMargins(10, 2, 6, 4)
        v.addWidget(self.lb_sem_favoritos)

        linha = QHBoxLayout()
        linha.setSpacing(0)
        self.lb_pastas = QLabel(T("Suas pastas").upper())
        self.lb_pastas.setObjectName("secao_nav")
        linha.addWidget(self.lb_pastas, 1)
        b = QToolButton()
        b.setObjectName("cmd_icone")
        b.setIcon(icone_mesa("mais"))
        b.setIconSize(QSize(15, 15))
        b.setToolTip(T("Adicionar pasta à biblioteca…"))
        b.clicked.connect(self.adicionar_pasta)
        linha.addWidget(b, 0, Qt.AlignmentFlag.AlignBottom)
        v.addLayout(linha)
        self.arvore = ArvorePastas(self)
        self.arvore.setObjectName("arvore_nav")
        self.arvore.setHeaderHidden(True)
        self.arvore.setFrameShape(QFrame.Shape.NoFrame)
        self.arvore.setIndentation(14)
        self.arvore.setIconSize(QSize(16, 16))
        self.arvore.itemClicked.connect(lambda it, _c: self._abrir_caminho(it.data(0, Qt.ItemDataRole.UserRole),
                                                                           raiz_item=it.parent() is None))
        self.arvore.itemExpanded.connect(self._arvore_expandiu)
        self.arvore.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.arvore.customContextMenuRequested.connect(self._menu_arvore)
        self.arvore.viewport().installEventFilter(self)
        v.addWidget(self.arvore, 1)
        self._marcado = None
        SoltarEmPastas(self.arvore.viewport(), self._pasta_na_arvore, self,
                       lambda pos: self._marcar_alvo(self.arvore.itemAt(pos) if pos is not None else None),
                       lambda pos: (it := self.arvore.itemAt(pos)) is not None and it.setExpanded(True))
        SoltarEmPastas(self.lista_favoritos.viewport(),
                       lambda pos: (it := self.lista_favoritos.itemAt(pos)) and it.data(Qt.ItemDataRole.UserRole), self,
                       lambda pos: self._marcar_alvo(self.lista_favoritos.itemAt(pos) if pos is not None else None))
        self.lb_dica_pastas = QLabel(T("Ctrl + clique: abre na próxima janela"))
        self.lb_dica_pastas.setObjectName("fraco")
        self.lb_dica_pastas.setWordWrap(True)
        self.lb_dica_pastas.setContentsMargins(10, 2, 6, 2)
        v.addWidget(self.lb_dica_pastas)
        b = QPushButton(T("Adicionar pasta…"))
        b.setObjectName("tracejado")
        b.setIcon(icone_mesa("mais"))
        b.clicked.connect(self.adicionar_pasta)
        v.addSpacing(6)
        v.addWidget(b)
        v.addSpacing(4)
        self.b_config = QPushButton(T("Configurações"))
        self.b_config.setObjectName("item_nav")
        self.b_config.setIcon(icone_mesa("engrenagem"))
        self.b_config.clicked.connect(lambda: self.config_pedida.emit())
        v.addWidget(self.b_config)
        lay.addWidget(nav)

        # --- meio: barra de comandos, janelas e rodapé ---
        meio = QWidget()
        mv = QVBoxLayout(meio)
        mv.setContentsMargins(10, 10, 10, 0)
        mv.setSpacing(8)
        barra = QFrame()
        barra.setObjectName("barra_comandos")
        bl = QHBoxLayout(barra)
        bl.setContentsMargins(12, 5, 12, 5)
        bl.setSpacing(2)
        self.botoes = {}
        self.b_novo = QToolButton()
        self.b_novo.setObjectName("cmd_novo")
        self.b_novo.setText(T("Novo"))
        self.b_novo.setIcon(icone_mesa("mais"))
        self.b_novo.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.b_novo.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.b_novo)
        a = menu.addAction(icone_mesa("pasta"), T("Nova pasta"), self.nova_pasta)
        a.setShortcut(QKeySequence("Ctrl+Shift+N"))
        a.setShortcutVisibleInContextMenu(True)
        menu.addAction(icone_mesa("mais"), T("Adicionar pasta à biblioteca…"), self.adicionar_pasta)
        self.b_novo.setMenu(menu)
        bl.addWidget(self.b_novo)
        self.botoes["nova"] = menu.actions()[0]   # "Nova pasta" só vale com uma pasta aberta

        def separador():
            f = QFrame()
            f.setObjectName("separador_mesa")
            f.setFixedSize(1, 22)
            bl.addSpacing(6)
            bl.addWidget(f)
            bl.addSpacing(6)

        def icone(chave, nome, texto, tecla, funcao):
            b = QToolButton()
            b.setObjectName("cmd_icone")
            b.setIcon(icone_mesa(nome))
            b.setIconSize(QSize(18, 18))
            b.setToolTip(f"{texto}  ({tecla})")
            b.clicked.connect(lambda _=False, f=funcao: f())
            bl.addWidget(b)
            self.botoes[chave] = b

        def texto_menu(nome, texto):
            b = QToolButton()
            b.setObjectName("cmd_texto")
            b.setText(texto)
            b.setIcon(icone_mesa(nome))
            b.setIconSize(QSize(16, 16))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            bl.addWidget(b)
            return b

        separador()
        icone("recortar", "recortar", T("Recortar"), "Ctrl+X", self.recortar)
        icone("copiar", "copiar", T("Copiar"), "Ctrl+C", self.copiar)
        icone("colar", "colar", T("Colar"), "Ctrl+V", self.colar)
        icone("renomear", "renomear", T("Renomear"), "F2", self.renomear_selecionado)
        icone("excluir", "excluir", T("Excluir"), "Del", self.excluir)
        separador()
        self.b_ordenar = texto_menu("ordenar", T("Ordenar"))
        self.menu_ordenar = QMenu(self.b_ordenar)
        self.menu_ordenar.aboutToShow.connect(self._preparar_menu_ordenar)
        self.b_ordenar.setMenu(self.menu_ordenar)
        self.b_exibir = texto_menu("exibir", T("Exibir"))
        self.menu_exibir = QMenu(self.b_exibir)
        self.menu_exibir.aboutToShow.connect(self._preparar_menu_exibir)
        self.b_exibir.setMenu(self.menu_exibir)
        b = QToolButton()
        b.setObjectName("cmd_texto")
        b.setText(T("Desfazer"))
        b.setIcon(icone_mesa("desfazer"))
        b.setIconSize(QSize(16, 16))
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        b.clicked.connect(lambda _=False: self.desfazer())
        bl.addWidget(b)
        self.botoes["desfazer"] = b
        bl.addStretch(1)
        self.b_detalhes = QToolButton()
        self.b_detalhes.setObjectName("cmd_texto")
        self.b_detalhes.setText(T("Detalhes"))
        self.b_detalhes.setIcon(icone_mesa("detalhes"))
        self.b_detalhes.setIconSize(QSize(16, 16))
        self.b_detalhes.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.b_detalhes.setCheckable(True)
        self.b_detalhes.setToolTip(T("Mostrar ou esconder o painel de detalhes (Alt+Shift+P)"))
        self.b_detalhes.clicked.connect(lambda _=False: self._alternar_detalhes())
        bl.addWidget(self.b_detalhes)
        bl.addSpacing(10)
        self.grupo_janelas = QButtonGroup(self)
        dicas = (T("Uma janela"), T("Duas janelas lado a lado"), T("Três janelas (uma grande e duas menores)"),
                 T("Quatro janelas em grade"))
        for n in range(1, 5):
            b = QToolButton()
            b.setIcon(_icone_layout(n))
            b.setIconSize(QSize(26, 18))
            b.setToolTip(dicas[n - 1])
            b.setCheckable(True)
            b.setObjectName("segmento_esq" if n == 1 else "segmento_dir" if n == 4 else "segmento_meio")
            self.grupo_janelas.addButton(b, n)
            bl.addWidget(b)
        self.grupo_janelas.idClicked.connect(self.definir_janelas)
        self._barra_topo.addWidget(barra)

        self.area = QWidget()
        self.area_lay = QVBoxLayout(self.area)
        self.area_lay.setContentsMargins(0, 0, 0, 0)
        mv.addWidget(self.area, 1)
        self.aviso = Aviso(self.desfazer)
        mv.addWidget(self.aviso)

        rodape = QFrame()
        rodape.setObjectName("rodape_bib")
        rl = QHBoxLayout(rodape)
        rl.setContentsMargins(6, 4, 6, 4)
        rl.setSpacing(0)
        self.lb_status = QLabel("")
        self.lb_status.setObjectName("fraco")
        self.lb_status.setTextFormat(Qt.TextFormat.RichText)
        rl.addWidget(self.lb_status, 1)
        self.grupo_modo = QButtonGroup(self)
        for i, (texto, dica) in enumerate(((T("Miniaturas"), T("Mostrar como miniaturas")),
                                           (T("Lista"), T("Mostrar como lista")))):
            b = QToolButton()
            b.setIcon(icone_mesa(("exibir", "lista")[i]))
            b.setIconSize(QSize(16, 16))
            b.setAccessibleName(texto)
            b.setToolTip(dica)
            b.setCheckable(True)
            b.setObjectName("segmento_esq" if i == 0 else "segmento_dir")
            self.grupo_modo.addButton(b, i)
            rl.addWidget(b)
        self.grupo_modo.idClicked.connect(self._modo_escolhido)
        # o tamanho fica em Configurações (e no Ctrl + roda do mouse)
        self.sl_tam = QSlider(Qt.Orientation.Horizontal)
        self.sl_tam.setRange(48, 256)
        self.sl_tam.setSingleStep(16)
        self.sl_tam.setPageStep(32)
        self.sl_tam.setToolTip(T("Tamanho das miniaturas (Ctrl + roda do mouse)"))
        self.sl_tam.valueChanged.connect(self._tamanho_escolhido)
        mv.addWidget(rodape)
        self.div_detalhes = QSplitter(Qt.Orientation.Horizontal)
        self.div_detalhes.setChildrenCollapsible(False)
        self.div_detalhes.setHandleWidth(6)
        self.div_detalhes.addWidget(meio)
        lay.addWidget(self.div_detalhes, 1)

        # --- detalhes (direita) ---
        self.det = QFrame()
        self.det.setObjectName("detalhes_bib")
        self.det.setMinimumWidth(240)
        self.det.setMaximumWidth(620)
        v = QVBoxLayout(self.det)
        v.setContentsMargins(16, 16, 16, 14)
        v.setSpacing(10)
        self.det_img = QLabel()
        self.det_img.setMinimumSize(200, 180)
        self.det_img.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.det_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.det_img.setObjectName("previa")
        self.det_3d = PreviaGirando(self.mini.cor_atual)
        self.det_3d.setToolTip(T("Arraste para girar  ·  Roda: zoom  ·  Dois cliques: abrir"))
        self.det_3d.abrir.connect(lambda: self._acao_detalhe(1))
        self.pilha_previa = QStackedWidget()
        self.pilha_previa.addWidget(self.det_img)
        self.pilha_previa.addWidget(self.det_3d)
        self.pilha_previa.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.pilha_previa.setFixedHeight(240)
        v.addWidget(self.pilha_previa)
        self._previa_de = None          # (caminho, data do arquivo) que está girando
        self._previa_cor = None
        self._trabalho_previa = Trabalhos(1)
        self._timer_previa = QTimer(self)
        self._timer_previa.setSingleShot(True)
        self._timer_previa.setInterval(220)
        self._timer_previa.timeout.connect(self._carregar_previa)
        self.det_nome = QLabel("")
        self.det_nome.setObjectName("nome")
        self.det_nome.setWordWrap(True)
        v.addWidget(self.det_nome)
        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.det_chip1 = QLabel("")
        self.det_chip1.setObjectName("chip_destaque")
        self.det_chip2 = QLabel("")
        self.det_chip2.setObjectName("chip")
        chips.addWidget(self.det_chip1)
        chips.addWidget(self.det_chip2)
        chips.addStretch(1)
        v.addLayout(chips)
        self.det_pasta = QLabel("")
        self.det_pasta.setObjectName("fraco")
        self.det_pasta.setWordWrap(True)
        v.addWidget(self.det_pasta)
        self.det_info = QLabel("")
        self.det_info.setTextFormat(Qt.TextFormat.RichText)
        self.det_info.setWordWrap(True)
        v.addWidget(self.det_info)
        v.addStretch(1)
        self.det_b1 = QPushButton("")
        self.det_b1.setObjectName("principal")
        self.det_b1.setMinimumHeight(38)
        self.det_b1.clicked.connect(lambda: self._acao_detalhe(1))
        v.addWidget(self.det_b1)
        linha = QHBoxLayout()
        linha.setSpacing(8)
        self.det_b2 = QPushButton("")
        self.det_b2.clicked.connect(lambda: self._acao_detalhe(2))
        linha.addWidget(self.det_b2)
        self.det_fat = QPushButton(T("Abrir no fatiador"))
        self.det_fat.clicked.connect(lambda: self._acao_detalhe(4))
        linha.addWidget(self.det_fat)
        v.addLayout(linha)
        self.det_b3 = QPushButton("")
        self.det_b3.setObjectName("plano")
        self.det_b3.clicked.connect(lambda: self._acao_detalhe(3))
        v.addWidget(self.det_b3)
        self.div_detalhes.addWidget(self.det)
        self.lugar_config = QFrame()          # as Configurações aparecem aqui quando pedidas na Biblioteca
        self.lugar_config.setObjectName("detalhes_bib")
        self.lugar_config.setMinimumWidth(330)
        self.lugar_config.setMaximumWidth(620)
        lc = QVBoxLayout(self.lugar_config)
        lc.setContentsMargins(16, 12, 12, 10)
        lc.setSpacing(8)
        linha = QHBoxLayout()
        lb = QLabel(T("Configurações"))
        lb.setObjectName("titulo_lateral")
        linha.addWidget(lb, 1)
        self.b_fechar_config = QToolButton()
        self.b_fechar_config.setObjectName("cmd_icone")
        self.b_fechar_config.setIcon(icone_mesa("fechar"))
        self.b_fechar_config.setIconSize(QSize(16, 16))
        self.b_fechar_config.setToolTip(T("Fechar"))
        linha.addWidget(self.b_fechar_config)
        lc.addLayout(linha)
        self.lugar_config.hide()
        self.div_detalhes.addWidget(self.lugar_config)
        self.div_detalhes.setStretchFactor(0, 1)
        self.div_detalhes.setStretchFactor(1, 0)
        self.div_detalhes.setStretchFactor(2, 0)
        largura = self.pastas.cfg.value("biblioteca_detalhes_largura", 300, type=int)
        self.div_detalhes.setSizes([1400, max(240, min(620, largura)), 360])
        self.div_detalhes.splitterMoved.connect(self._detalhes_redimensionado)
        mostrar = self.pastas.cfg.value("biblioteca_detalhes", True, type=bool)
        self.det.setVisible(mostrar)
        self.b_detalhes.setChecked(mostrar)
        s = QShortcut(QKeySequence("Alt+Shift+P"), self)
        s.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        s.activated.connect(self._alternar_detalhes)
        self._mostrar_detalhes()

    def _atalhos(self):
        for tecla, funcao in (("Ctrl+C", self.copiar), ("Ctrl+X", self.recortar), ("Ctrl+V", self.colar),
                              ("F2", self.renomear_selecionado), ("Ctrl+Shift+N", self.nova_pasta),
                              ("Ctrl+D", self.duplicar), ("F5", self.atualizar), ("F6", self.proxima_janela),
                              ("Ctrl+T", lambda: self.ativo.nova_aba()),
                              ("Ctrl+W", lambda: self.ativo.fechar_aba_atual()),
                              ("Alt+Left", lambda: self.ativo.historico_voltar()),
                              ("Alt+Right", lambda: self.ativo.historico_avancar()),
                              ("Alt+Up", lambda: self.ativo.voltar())):
            s = QShortcut(QKeySequence(tecla), self)
            s.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            s.activated.connect(funcao)

    def definir_canto(self, widget, lado="direita"):
        """Põe um widget na linha das abas (a troca Biblioteca / Visualizador), à esquerda ou à direita."""
        antigo = getattr(self, "_canto", None)
        if antigo is not None and antigo is not widget:
            antigo.hide()
        self._canto, self._lado_canto = widget, lado
        if widget is not None:
            widget.setParent(self.topo)
            widget.adjustSize()
            widget.show()
        self.topo.installEventFilter(self)
        for p in self.paineis:
            self._folga_abas(p)
        self._posicionar_canto()

    def _folga_abas(self, p):
        w = getattr(self, "_canto", None)
        folga = w.sizeHint().width() + 12 if w is not None else 0
        esq = folga if getattr(self, "_lado_canto", "") == "esquerda" else 0
        p.linha_abas.setContentsMargins(esq, 0, folga - esq, 0)

    def _posicionar_canto(self):
        w = getattr(self, "_canto", None)
        if w is not None:
            w.adjustSize()
            w.move(10 if self._lado_canto == "esquerda" else self.topo.width() - w.width() - 10, 6)
            w.raise_()

    def eventFilter(self, obj, ev):
        if obj is getattr(self, "topo", None) and ev.type() == QEvent.Type.Resize:
            self._posicionar_canto()
            return False
        # botão do meio numa pasta da esquerda = abrir na próxima janela
        if ev.type() == QEvent.Type.MouseButtonRelease and ev.button() == Qt.MouseButton.MiddleButton:
            if obj is self.arvore.viewport():
                it = self.arvore.itemAt(ev.position().toPoint())
                if it is not None:
                    self._abrir_caminho(it.data(0, Qt.ItemDataRole.UserRole), outra=True,
                                        raiz_item=it.parent() is None)
                return True
            if obj is self.lista_favoritos.viewport():
                it = self.lista_favoritos.itemAt(ev.position().toPoint())
                if it is not None:
                    self._abrir_caminho(it.data(Qt.ItemDataRole.UserRole), outra=True)
                return True
        return super().eventFilter(obj, ev)

    # ================= janelas (1 a 4) =================
    def _padrao(self):
        return self.pastas.lista[0] if len(self.pastas.lista) == 1 else None

    def _novo_painel(self):
        p = PainelArquivos(self, len(self.paineis))
        p.abrir_pedido.connect(lambda c: self.abrir_pedido.emit(c))
        p.adicionar_pedido.connect(lambda c: self.adicionar_pedido.emit(c))
        p.ativado.connect(self.ativar)
        p.local_mudou.connect(self._atualizar_marcas)
        p.local_mudou.connect(lambda q=p: self._atualizar_status() if q is self.ativo else None)
        p.selecao_mudou.connect(lambda q=p: self._selecao_mudou(q))
        self.pilha_topo.addWidget(p.cabecalho)
        self._folga_abas(p)
        p.hide()
        self.paineis.append(p)
        return p

    def visiveis(self):
        return self.paineis[:self.n]

    def definir_janelas(self, n, salvar=True):
        n = max(1, min(self.MAX_PAINEIS, int(n)))
        while len(self.paineis) < n:
            p = self._novo_painel()
            base = self.ativo or (self.paineis[0] if self.paineis[:-1] else None)
            if base is not None and base is not p:
                p.nova_aba(base._raiz, base.atual)
            else:
                p.nova_aba(self._padrao(), self._padrao())
        self.n = n
        self._maximizado = None
        for p in self.paineis:
            p.hide()
            p.setParent(self)
        if self._divisoria is not None:
            self._divisoria.setParent(None)
            self._divisoria.deleteLater()
        vis = self.visiveis()

        def divisoria(orient, filhos):
            s = QSplitter(orient)
            s.setChildrenCollapsible(False)
            s.setHandleWidth(8)
            for f in filhos:
                s.addWidget(f)
            s.setSizes([1000] * len(filhos))
            return s

        H, V = Qt.Orientation.Horizontal, Qt.Orientation.Vertical
        if n == 1:
            raiz = divisoria(H, vis)
        elif n == 2:
            raiz = divisoria(H, vis)
        elif n == 3:
            raiz = divisoria(H, [vis[0], divisoria(V, vis[1:])])
        else:
            raiz = divisoria(H, [divisoria(V, [vis[0], vis[2]]), divisoria(V, [vis[1], vis[3]])])
        self._divisoria = raiz
        self.area_lay.addWidget(raiz)
        for p in vis:
            p.show()
            p.definir_numero(n)
            if self.carregada and p._ultimo is None:
                p.carregar()
        for p in self.paineis[n:]:
            p.hide()
        self.grupo_janelas.button(n).setChecked(True)
        self.lb_dica_pastas.setVisible(n > 1)
        alvo = self.ativo if self.ativo in vis else vis[0]
        self.ativo = None
        self.ativar(alvo)
        self._atualizar_marcas()
        if salvar:
            self.salvar_estado_depois()

    def ativar(self, painel):
        if painel is self.ativo or painel not in self.visiveis():
            return
        self.ativo = painel
        self.pilha_topo.setCurrentWidget(painel.cabecalho)
        for p in self.paineis:
            p.definir_ativo(p is painel, self.n > 1)
        self._atualizar_marcas()
        self.visual_mudou(painel)
        self._selecao_mudou(painel)

    def proxima_janela(self):
        vis = [p for p in self.visiveis() if p.isVisible()]
        if len(vis) < 2:
            return
        p = vis[(vis.index(self.ativo) + 1) % len(vis)] if self.ativo in vis else vis[0]
        self.ativar(p)
        p.lista.setFocus()

    def maximizar(self, painel):
        """Dois cliques na aba: a janela ocupa tudo; mais dois cliques e volta pra grade."""
        if self.n == 1:
            return
        if self._maximizado is painel:
            self._maximizado = None
            for p in self.visiveis():
                p.show()
        else:
            self._maximizado = painel
            for p in self.visiveis():
                p.setVisible(p is painel)
        self.ativar(painel)

    # ---- guardar e voltar como estava ----
    def salvar_estado_depois(self):
        self._timer_salvar.start()

    def salvar_estado(self):
        try:
            estado = {"n": self.n, "paineis": [p.estado() for p in self.paineis]}
            self.pastas.cfg.setValue("biblioteca_janelas", json.dumps(estado))
        except Exception as ex:
            _registrar_erro(f"salvar janelas da biblioteca: {ex!r}")

    def _restaurar_estado(self):
        cfg = self.pastas.cfg
        try:
            estado = json.loads(str(cfg.value("biblioteca_janelas", "") or "{}"))
        except (ValueError, TypeError):
            estado = {}
        if not isinstance(estado, dict):
            estado = {}
        paineis = estado.get("paineis") if isinstance(estado.get("paineis"), list) else []
        if not paineis:   # vindo da versão antiga: aproveita o modo e o tamanho que já estavam escolhidos
            paineis = [{"modo": str(cfg.value("biblioteca_modo", "miniaturas")),
                        "tam": int(cfg.value("biblioteca_tamanho", 128, type=int))}]
        for est in paineis[:self.MAX_PAINEIS]:
            self._novo_painel().restaurar(est, self._padrao())
        try:
            n = int(estado.get("n", 1))
        except (TypeError, ValueError):
            n = 1
        self.definir_janelas(n, salvar=False)

    # ================= pastas cadastradas =================
    def _pasta_na_arvore(self, pos):
        it = self.arvore.itemAt(pos)
        return it.data(0, Qt.ItemDataRole.UserRole) if it is not None else None

    def _marcar_alvo(self, it):
        """Pinta a pasta (da árvore ou dos Favoritos) onde o arquivo vai cair."""
        if it is self._marcado:
            return
        for quem, cor in ((self._marcado, QBrush()), (it, QBrush(QColor(0, 174, 155, 90)))):
            if quem is not None:
                try:
                    quem.setBackground(0, cor) if isinstance(quem, QTreeWidgetItem) else quem.setBackground(cor)
                except RuntimeError:
                    pass
        self._marcado = it

    def _preencher_pastas_mantendo(self):
        """Refaz a árvore depois de mexer nos arquivos, deixando abertas as pastas que estavam abertas."""
        abertas = set()

        def anotar(it):
            if it.isExpanded() and it.data(0, Qt.ItemDataRole.UserRole):
                abertas.add(_norm(it.data(0, Qt.ItemDataRole.UserRole)))
                for k in range(it.childCount()):
                    anotar(it.child(k))

        def abrir(it):
            c = it.data(0, Qt.ItemDataRole.UserRole)
            if c and _norm(c) in abertas:
                it.setExpanded(True)
                for k in range(it.childCount()):
                    abrir(it.child(k))
        for i in range(self.arvore.topLevelItemCount()):
            anotar(self.arvore.topLevelItem(i))
        rolagem = self.arvore.verticalScrollBar().value()
        self._marcado = None
        self._preencher_pastas()
        for i in range(self.arvore.topLevelItemCount()):
            abrir(self.arvore.topLevelItem(i))
        self.arvore.verticalScrollBar().setValue(rolagem)

    def e_raiz(self, caminho):
        return bool(caminho) and any(mesmo_caminho(caminho, r) for r in self.pastas.lista)

    def _item_arvore(self, caminho, nome=None):
        it = QTreeWidgetItem([nome or nome_do_item(caminho)])
        it.setData(0, Qt.ItemDataRole.UserRole, caminho)
        it.setIcon(0, icone_mesa("pasta"))
        it.setToolTip(0, caminho)
        try:
            with os.scandir(caminho) as entradas:
                if any(e.is_dir() and not e.name.startswith(".") for e in entradas):
                    it.addChild(QTreeWidgetItem(["…"]))   # marcador: as subpastas vêm ao abrir
        except OSError:
            pass
        return it

    def _arvore_expandiu(self, it):
        if it.parent() is None:       # abre uma e fecha as outras: as pastas adicionadas continuam à vista
            for i in range(self.arvore.topLevelItemCount()):
                outra = self.arvore.topLevelItem(i)
                if outra is not it and outra.isExpanded():
                    outra.setExpanded(False)
        if it.childCount() == 1 and it.child(0).data(0, Qt.ItemDataRole.UserRole) is None:
            it.takeChild(0)
            subs, _ = conteudo_da_pasta(it.data(0, Qt.ItemDataRole.UserRole))
            for sub in subs:
                it.addChild(self._item_arvore(sub))

    def _preencher_pastas(self):
        self.arvore.clear()
        self.b_todas.setVisible(len(self.pastas.lista) > 1)
        self.arvore.sumidas = {p for p in self.pastas.lista if not os.path.isdir(p)}
        for p in self.pastas.lista:
            self.arvore.addTopLevelItem(self._item_arvore(p))
        self._preencher_favoritos()
        self._atualizar_marcas()

    def _atualizar_marcas(self):
        """O número ao lado da pasta mostra em qual janela ela está aberta; a da janela ativa fica marcada."""
        vis = self.visiveis()
        ativa = self.ativo.atual if (self.ativo and not self.ativo._especial) else "?"
        atual_item = None
        for linha in range(self.arvore.topLevelItemCount()):
            it = self.arvore.topLevelItem(linha)
            raiz = it.data(0, Qt.ItemDataRole.UserRole)
            nome = nome_do_item(raiz) if raiz else T("Todas as pastas")
            nums = [i for i, p in enumerate(vis) if not p._especial and
                    ((raiz is None and p.atual is None) or (raiz and p.atual and dentro_de(p.atual, raiz)))]
            it.setText(0, nome + ("   " + " ".join(NUMEROS_PAINEL[i] for i in nums) if self.n > 1 and nums else ""))
            if ativa != "?" and ((raiz is None and ativa is None) or (raiz and ativa and dentro_de(ativa, raiz))):
                atual_item = it
                # desce na árvore até a pasta aberta, se ela já estiver carregada
                while ativa and raiz and not mesmo_caminho(atual_item.data(0, Qt.ItemDataRole.UserRole), ativa):
                    prox = None
                    for k in range(atual_item.childCount()):
                        filho = atual_item.child(k)
                        c = filho.data(0, Qt.ItemDataRole.UserRole)
                        if c and dentro_de(ativa, c):
                            prox = filho
                            break
                    if prox is None:
                        break
                    atual_item = prox
        self.arvore.blockSignals(True)
        if atual_item is not None:
            self.arvore.setCurrentItem(atual_item)
        else:
            self.arvore.clearSelection()
        self.arvore.blockSignals(False)
        for b, sim in ((self.b_recentes, bool(self.ativo and self.ativo._especial == "recentes")),
                       (self.b_todas, ativa is None)):
            b.setProperty("ativo", sim)
            b.style().unpolish(b)
            b.style().polish(b)

    def _painel_destino(self, outra):
        """A janela onde abrir: a ativa, ou a próxima (Ctrl + clique / botão do meio)."""
        if self.ativo is None:
            return None, False
        outra = outra or bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ControlModifier)
        if not outra:
            return self.ativo, False
        if self.n == 1:   # só uma janela: abre numa aba nova
            return self.ativo, True
        vis = self.visiveis()
        alvo = vis[(vis.index(self.ativo) + 1) % self.n] if self.ativo in vis else vis[0]
        if self._maximizado is not None:
            self.maximizar(self._maximizado)
        return alvo, False

    def _abrir_caminho(self, caminho, outra=False, raiz_item=False):
        """Abre uma pasta da árvore ou dos Favoritos (None = Todas as pastas)."""
        if caminho is not None and not os.path.isdir(caminho):
            self.aviso.mostrar(T("A pasta “{n}” não existe mais.", n=nome_do_item(caminho)), segundos=4)
            return
        painel, nova_aba = self._painel_destino(outra)
        if painel is None:
            return
        raiz = caminho if raiz_item else (painel.raiz_de(caminho) if caminho else None)
        if caminho is not None and raiz is None:
            self.aviso.mostrar(T("Essa pasta não está mais na biblioteca."), segundos=4)
            return
        if painel._raiz is not None and not raiz_item and raiz is not None and painel._raiz == raiz:
            raiz = painel._raiz
        painel.abrir_local(raiz, caminho, nova_aba)
        self.ativar(painel)

    def _clique_recentes(self):
        painel, nova_aba = self._painel_destino(False)
        if painel is not None:
            painel.mostrar_recentes(nova_aba)
            self.ativar(painel)

    def recentes(self):
        try:
            lista = json.loads(str(self.pastas.cfg.value("recentes", "") or "[]"))
        except (ValueError, TypeError):
            lista = []
        return [c for c in lista if isinstance(c, str)]

    def anotar_recentes(self, caminhos):
        """Chamado quando modelos são abertos: entram no topo da lista de Recentes."""
        lista = [c for c in self.recentes() if not any(mesmo_caminho(c, n) for n in caminhos)]
        lista = [os.path.normpath(c) for c in caminhos if os.path.isfile(c)] + lista
        self.pastas.cfg.setValue("recentes", json.dumps(lista[:40]))
        for p in self.visiveis():
            if p._especial == "recentes" and p._ultimo is not None:
                p.carregar()

    # ---- favoritos ----
    def favoritos(self):
        try:
            lista = json.loads(str(self.pastas.cfg.value("favoritos", "") or "[]"))
        except (ValueError, TypeError):
            lista = []
        return [c for c in lista if isinstance(c, str)]

    def e_favorito(self, caminho):
        return any(mesmo_caminho(caminho, f) for f in self.favoritos())

    def alternar_favorito(self, caminho):
        favs = self.favoritos()
        if self.e_favorito(caminho):
            favs = [f for f in favs if not mesmo_caminho(f, caminho)]
        else:
            favs.append(os.path.normpath(caminho))
        self.pastas.cfg.setValue("favoritos", json.dumps(favs))
        self._preencher_favoritos()

    def _preencher_favoritos(self):
        self.lista_favoritos.clear()
        for f in self.favoritos():
            it = QListWidgetItem(icone_mesa("estrela"), nome_do_item(f))
            it.setData(Qt.ItemDataRole.UserRole, f)
            it.setToolTip(f)
            if not os.path.isdir(f):
                it.setForeground(QColor("#6b7178"))
            self.lista_favoritos.addItem(it)
        n = self.lista_favoritos.count()
        self.lista_favoritos.setFixedHeight(max(1, n) * 32 + 4)
        self.lista_favoritos.setVisible(n > 0)
        self.lb_sem_favoritos.setVisible(n == 0)

    def _menu_favorito(self, pos):
        it = self.lista_favoritos.itemAt(pos)
        if it is None:
            return
        caminho = it.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        a_abrir = menu.addAction(T("Abrir"))
        a_aba = menu.addAction(T("Abrir em nova aba"))
        menu.addSeparator()
        a_tirar = menu.addAction(icone_mesa("estrela"), T("Remover dos Favoritos"))
        escolha = menu.exec(QCursor.pos())
        if escolha is a_abrir:
            self._abrir_caminho(caminho)
        elif escolha is a_aba and os.path.isdir(caminho):
            self.ativo.abrir_local(self.ativo.raiz_de(caminho), caminho, True)
        elif escolha is a_tirar:
            self.alternar_favorito(caminho)

    def _menu_arvore(self, pos):
        it = self.arvore.itemAt(pos)
        if it is None:
            return
        caminho = it.data(0, Qt.ItemDataRole.UserRole)
        raiz_item = it.parent() is None
        menu = QMenu(self)
        a_abrir = menu.addAction(T("Abrir"))
        a_aba = menu.addAction(T("Abrir em nova aba"))
        a_outra = menu.addAction(T("Abrir na próxima janela")) if self.n > 1 else None
        a_fav = a_tirar = a_explorer = None
        if caminho:
            menu.addSeparator()
            a_fav = menu.addAction(icone_mesa("estrela"), T("Remover dos Favoritos") if self.e_favorito(caminho)
                                   else T("Fixar em Favoritos"))
            if sys.platform == "win32":
                a_explorer = menu.addAction(T("Mostrar no Explorer"))
            if raiz_item:
                menu.addSeparator()
                a_tirar = menu.addAction(T("Remover da biblioteca"))
        escolha = menu.exec(QCursor.pos())
        if escolha is None:
            return
        if escolha is a_abrir:
            self._abrir_caminho(caminho, raiz_item=raiz_item)
        elif escolha is a_aba:
            raiz = caminho if raiz_item else self.ativo.raiz_de(caminho)
            self.ativo.abrir_local(raiz, caminho, True)
        elif a_outra is not None and escolha is a_outra:
            self._abrir_caminho(caminho, outra=True, raiz_item=raiz_item)
        elif a_fav is not None and escolha is a_fav:
            self.alternar_favorito(caminho)
        elif a_explorer is not None and escolha is a_explorer:
            abrir_no_explorer(caminho)
        elif a_tirar is not None and escolha is a_tirar:
            self.pastas.remover(caminho)

    # ---- rodapé: quantidade, modo e tamanho da janela ativa ----
    def visual_mudou(self, painel):
        if painel is not self.ativo or not hasattr(self, "grupo_modo"):
            return
        self.grupo_modo.button(painel.grupo_modo.checkedId()).setChecked(True)
        self.sl_tam.blockSignals(True)
        self.sl_tam.setValue(painel.sl_tam.value())
        self.sl_tam.blockSignals(False)
        self.tamanho_mudou.emit(painel.sl_tam.value())

    def _modo_escolhido(self, i):
        if self.ativo:
            self.ativo.grupo_modo.button(i).setChecked(True)
            self.ativo._aplicar_visual()

    def _tamanho_escolhido(self, valor):
        if self.ativo:
            self.ativo.sl_tam.setValue(valor)

    def _atualizar_status(self):
        p = self.ativo
        if p is None or not hasattr(self, "lb_status"):
            return
        qtd = p.lista.count()
        sel = p.lista.selectedItems()
        texto = T("{n} itens", n=num(qtd, 0)) if qtd != 1 else T("1 item")
        if sel:
            total = 0
            for i in sel:
                c = i.data(Qt.ItemDataRole.UserRole)
                if c and i.data(PAPEL_TIPO) == "modelo":
                    try:
                        total += os.path.getsize(c)
                    except OSError:
                        pass
            extra = T("{n} selecionados", n=num(len(sel), 0)) if len(sel) > 1 else T("1 selecionado")
            if total:
                extra += f" · {tamanho_legivel(total)}"
            texto += f"   <span style='color:{COR_DESTAQUE}'>{extra}</span>"
        self.lb_status.setText(texto)

    def _preparar_menu_ordenar(self):
        m = self.menu_ordenar
        m.clear()
        if self.ativo is None:
            return
        campo, desc = self.ativo.ordem
        grupo = QActionGroup(m)
        for chave, texto in (("nome", T("Nome")), ("data", T("Data de modificação")),
                             ("tamanho", T("Tamanho")), ("tipo", T("Tipo"))):
            a = m.addAction(texto, lambda k=chave: self._ordenar_por(k, None))
            a.setCheckable(True)
            a.setChecked(campo == chave)
            grupo.addAction(a)
        m.addSeparator()
        grupo2 = QActionGroup(m)
        for valor, texto in ((False, T("Crescente")), (True, T("Decrescente"))):
            a = m.addAction(texto, lambda v=valor: self._ordenar_por(None, v))
            a.setCheckable(True)
            a.setChecked(desc == valor)
            grupo2.addAction(a)

    def _ordenar_por(self, campo, desc):
        p = self.ativo
        if p is None:
            return
        c, d = p.ordem
        p.ordem = (campo or c, d if desc is None else desc)
        p.carregar()
        self.salvar_estado_depois()

    def _preparar_menu_exibir(self):
        m = self.menu_exibir
        m.clear()
        if self.ativo is None:
            return
        grupo = QActionGroup(m)
        for i, texto in ((0, T("Miniaturas")), (1, T("Lista"))):
            a = m.addAction(texto, lambda k=i: (self.grupo_modo.button(k).setChecked(True), self._modo_escolhido(k)))
            a.setCheckable(True)
            a.setChecked(self.ativo.grupo_modo.checkedId() == i)
            grupo.addAction(a)
        m.addSeparator()
        a = m.addAction(T("Painel de detalhes"), self._alternar_detalhes)
        a.setCheckable(True)
        a.setChecked(self.det.isVisible())

    def _alternar_detalhes(self):
        mostrar = not self.det.isVisible()
        self.det.setVisible(mostrar)
        self.b_detalhes.setChecked(mostrar)
        self.pastas.cfg.setValue("biblioteca_detalhes", mostrar)
        if mostrar:
            self._timer_detalhes.start()

    def _detalhes_redimensionado(self, *_):
        if self.det.isVisible():
            self.pastas.cfg.setValue("biblioteca_detalhes_largura", self.det.width())
            self.pilha_previa.setFixedHeight(max(200, min(self.det.width() - 50, 520)))
            self._timer_detalhes.start()   # refaz a prévia no tamanho novo

    PREVIA_MAX = 150 * 1024 * 1024      # arquivo maior que isso fica só com a miniatura

    def _pedir_previa(self, caminho):
        """Mostra a miniatura parada e, logo depois, o modelo girando."""
        try:
            st = os.stat(caminho)
        except OSError:
            st = None
        chave = (caminho, st.st_mtime_ns) if st is not None else None
        if chave is not None and chave == self._previa_de:
            self.pilha_previa.setCurrentWidget(self.det_3d)
            self.det_3d.update()
            return
        self.pilha_previa.setCurrentWidget(self.det_img)
        self._previa_quer = chave
        if chave is not None and st.st_size <= self.PREVIA_MAX and self.pastas.cfg.value("previa_girando", True, type=bool):
            self._timer_previa.start()

    def _sem_previa(self):
        self._previa_quer = None
        self._timer_previa.stop()
        self.pilha_previa.setCurrentWidget(self.det_img)

    def _carregar_previa(self):
        chave = getattr(self, "_previa_quer", None)
        if chave is None or not self.det.isVisible():
            return

        def ler():
            if self._previa_quer != chave:      # a pessoa já escolheu outro
                return None
            t = carregar_para_miniatura(chave[0])
            pts = t.reshape(-1, 3)
            t = t - (pts.min(0) + pts.max(0)) / 2
            n = normais_suaves(t, calcular_normais(t)) if len(t) <= 150_000 else np.repeat(calcular_normais(t), 3, axis=0)
            return t.reshape(-1, 3), n, float(np.linalg.norm(t.reshape(-1, 3)[::max(1, len(t) // 50000)], axis=1).max())

        def chegou(r, _erro):
            if r is None or self._previa_quer != chave:
                return
            self._previa_de = chave
            self.det_3d.mostrar(*r)
            self.pilha_previa.setCurrentWidget(self.det_3d)
        self._trabalho_previa.pool.clear()
        self._trabalho_previa.fazer(ler, chegou)

    def _tam_previa(self):
        return max(160, min(self.det.width() - 40, self.pilha_previa.height() - 16))

    def _pastas_mudaram(self):
        self._preencher_pastas()
        for p in self.paineis:
            p.raizes_mudaram()
            if p._ultimo is not None or p in self.visiveis():
                p.carregar()
        if self._escolher and self.ativo:
            self.ativo.ir_para(self._escolher)
            self.aviso.mostrar(T("“{n}” agora está em Suas pastas.", n=nome_do_item(self._escolher)), segundos=5)
        self._escolher = None

    def adicionar_pasta(self):
        pasta = QFileDialog.getExistingDirectory(self, T("Adicionar pasta à biblioteca"))
        if pasta:
            self._escolher = os.path.normpath(pasta)
            self.pastas.adicionar(pasta)

    # ================= carregar =================
    def mostrar(self):
        if not self.carregada:
            self.carregada = True
            for p in self.visiveis():
                p.carregar()
        self._mostrar_cache()
        self._atualizar_botoes()
        if self.ativo:
            self.ativo.lista.setFocus()

    def atualizar(self):
        for p in self.visiveis():
            p.carregar()

    def _depois_de_mudar(self, selecionar=None):
        """Depois de mexer nos arquivos: recarrega as janelas e marca o que acabou de chegar."""
        self.pastas.resumo.esquecer()
        self._preencher_pastas_mantendo()
        selecionar = selecionar or []
        for p in self.paineis:
            if p._ultimo is None and p not in self.visiveis():
                continue
            aqui = [c for c in selecionar if p.atual and mesmo_caminho(os.path.dirname(c), p.atual)]
            p.carregar(selecionar=aqui or None)
        self.pastas.arquivos_mudaram.emit()
        self._atualizar_botoes()

    def _miniatura_pronta(self, caminho):
        if self.isVisible() and not self.mini._pendentes:
            self._mostrar_cache()
        if caminho in self._detalhe_exemplos:
            self._timer_detalhes.start()

    # ---- cache ----
    def _mostrar_cache(self):
        qtd, total = self.mini.tamanho_cache()
        self.cache_mudou.emit(T("{n} no disco  ·  {mb} MB", n=num(qtd, 0), mb=num(total / (1024 * 1024), 1))
                              if qtd else T("Cache vazio"))

    def limpar_cache(self):
        qtd, total = self.mini.tamanho_cache()
        if qtd == 0:
            self.cache_mudou.emit(T("Cache vazio"))
            return
        r = QMessageBox.question(
            self, T("Limpar cache de miniaturas"),
            T("Apagar as miniaturas salvas ({n} · {mb} MB)?\n\nSeus modelos não serão alterados. As miniaturas serão "
              "geradas de novo quando necessário.", n=num(qtd, 0), mb=num(total / (1024 * 1024), 1)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if r != QMessageBox.StandardButton.Yes:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.mini.limpar_cache()
        finally:
            QApplication.restoreOverrideCursor()

    def _cache_limpo(self):
        if self.carregada:
            self.atualizar()
        self._mostrar_cache()

    # ================= botões e menus =================
    def _mexiveis(self, caminhos):
        return [c for c in caminhos if not self.e_raiz(c)]

    def _tem_area(self):
        return bool(area_ler()[0])

    def _atualizar_botoes(self):
        p = self.ativo
        if p is None:
            return
        sel = p.selecionados()
        mexe = self._mexiveis(sel)
        self.botoes["nova"].setEnabled(p.pasta_destino() is not None)
        self.botoes["recortar"].setEnabled(bool(mexe))
        self.botoes["copiar"].setEnabled(bool(sel))
        self.botoes["colar"].setEnabled(p.pasta_destino() is not None and self._tem_area())
        self.botoes["renomear"].setEnabled(len(sel) == 1 and bool(mexe))
        self.botoes["excluir"].setEnabled(bool(mexe))
        self.botoes["desfazer"].setEnabled(bool(self.historico))
        self.botoes["desfazer"].setToolTip(
            f"{T('Desfazer')}: {self.historico[-1][0]}  (Ctrl+Z)" if self.historico else f"{T('Desfazer')}  (Ctrl+Z)")

    def menu_itens(self, painel, caminhos):
        if not caminhos:
            return
        menu = QMenu(self)
        acoes = {}

        def add(chave, texto, atalho=None, ativo=True):
            a = menu.addAction(texto)
            if atalho:
                a.setShortcut(QKeySequence(atalho))
                a.setShortcutVisibleInContextMenu(True)
            a.setEnabled(ativo)
            acoes[a] = chave

        pastas = [c for c in caminhos if os.path.isdir(c)]
        modelos = [c for c in caminhos if not os.path.isdir(c)]
        so_um = len(caminhos) == 1
        mexe = self._mexiveis(caminhos)
        if so_um and pastas:
            add("entrar", T("Entrar na pasta"))
            add("aba", T("Abrir em nova aba"))
            if self.n > 1:
                add("outra", T("Abrir na próxima janela"))
            add("favorito", T("Remover dos Favoritos") if self.e_favorito(pastas[0]) else T("Fixar em Favoritos"))
            menu.addSeparator()
            add("abrir_todos", T("Abrir todos juntos"))
            add("add_todos", T("Adicionar todos à mesa"))
        elif not pastas:
            add("abrir", T("Abrir") if so_um else T("Abrir {n} modelos juntos", n=len(modelos)))
            add("add", T("Adicionar à mesa"))
            if sys.platform == "win32" and all(c.lower().endswith(FORMATOS_FATIADOR) for c in modelos):
                add("fatiador", T("Abrir no fatiador ({f})", f=ler_fatiador()[0]))
        else:
            add("abrir_todos", T("Abrir todos juntos"))
            add("add_todos", T("Adicionar todos à mesa"))
        if so_um and modelos and modelos[0].lower().endswith(".zip"):
            add("extrair", T("Extrair aqui"))
        menu.addSeparator()
        add("recortar", T("Recortar"), "Ctrl+X", bool(mexe))
        add("copiar", T("Copiar"), "Ctrl+C")
        if so_um and pastas:
            add("colar_em", T("Colar dentro desta pasta"), ativo=self._tem_area())
        elif painel.pasta_destino():
            add("colar", T("Colar"), "Ctrl+V", self._tem_area())
        add("duplicar", T("Duplicar"), "Ctrl+D", bool(mexe))
        add("mover_para", T("Mover ou copiar para…"))
        add("renomear", T("Renomear"), "F2", so_um and bool(mexe))
        add("excluir", T("Excluir"), "Del", bool(mexe))
        if so_um and sys.platform == "win32":
            menu.addSeparator()
            add("explorer", T("Mostrar no Explorer") if pastas else T("Mostrar na pasta"))
        if modelos and not pastas and EXTRAS_MENU_ARQUIVOS:
            menu.addSeparator()
            _aplicar_extras(EXTRAS_MENU_ARQUIVOS, menu, list(modelos))
        chave = acoes.get(menu.exec(QCursor.pos()))
        if not chave:
            return
        if chave == "entrar":
            painel.entrar(pastas[0])
        elif chave == "aba":
            painel.nova_aba(painel._raiz, pastas[0])
        elif chave == "outra":
            vis = self.visiveis()
            alvo = vis[(vis.index(painel) + 1) % self.n]
            alvo._raiz = painel.raiz_de(pastas[0])
            alvo.entrar(pastas[0])
            self.ativar(alvo)
        elif chave in ("abrir", "add"):
            (self.abrir_pedido if chave == "abrir" else self.adicionar_pedido).emit(modelos)
        elif chave in ("abrir_todos", "add_todos"):
            todos = self._modelos_de(caminhos)
            if todos and _confirmar_muitos(self, len(todos)):
                (self.abrir_pedido if chave == "abrir_todos" else self.adicionar_pedido).emit(todos)
        elif chave == "fatiador":
            abrir_no_fatiador(self, modelos)
        elif chave == "favorito":
            self.alternar_favorito(pastas[0])
        elif chave == "extrair":
            self.extrair(modelos[0])
        elif chave == "recortar":
            self.recortar()
        elif chave == "copiar":
            self.copiar()
        elif chave == "colar":
            self.colar()
        elif chave == "colar_em":
            caminhos_area, mover = area_ler()
            self.transferir(caminhos_area, pastas[0], mover, limpar_area=mover)
        elif chave == "duplicar":
            self.duplicar()
        elif chave == "mover_para":
            self.mover_para(caminhos)
        elif chave == "renomear":
            painel.editar(caminhos[0])
        elif chave == "excluir":
            self.excluir()
        elif chave == "explorer":
            (abrir_no_explorer if pastas else mostrar_na_pasta)(caminhos[0])

    def menu_vazio(self, painel):
        menu = QMenu(self)
        destino = painel.pasta_destino()
        a_nova = menu.addAction(T("Nova pasta"))
        a_nova.setEnabled(destino is not None)
        a_colar = menu.addAction(T("Colar"))
        a_colar.setEnabled(destino is not None and self._tem_area())
        menu.addSeparator()
        a_atualizar = menu.addAction(T("Atualizar"))
        a_explorer = None
        if destino and sys.platform == "win32":
            a_explorer = menu.addAction(T("Mostrar no Explorer"))
        escolha = menu.exec(QCursor.pos())
        if escolha is a_nova:
            self.nova_pasta()
        elif escolha is a_colar:
            self.colar()
        elif escolha is a_atualizar:
            painel.carregar()
        elif a_explorer is not None and escolha is a_explorer:
            abrir_no_explorer(destino)

    @staticmethod
    def _modelos_de(caminhos):
        todos = []
        for c in caminhos:
            if os.path.isdir(c):
                todos.extend(modelos_dentro(c))
            elif _e_modelo(c):
                todos.append(c)
        return list(dict.fromkeys(todos))

    # ================= operações =================
    def _registrar(self, descricao, passos):
        if passos:
            self.historico.append((descricao, passos))
            del self.historico[:-self.MAX_DESFAZER]
            self.aviso.mostrar(descricao, desfazer=True)
        self._atualizar_botoes()

    def _erros(self, erros):
        if erros:
            mostrar = erros[:12] + ([T("…e mais {n}", n=len(erros) - 12)] if len(erros) > 12 else [])
            QMessageBox.warning(self, nome_app(), T("Alguns itens não deram certo:") + "\n\n" + "\n".join(mostrar))

    def _texto_feito(self, chave, feitos, destino=None):
        if len(feitos) == 1:
            textos = {"movido": T("“{a}” movido para “{p}”"), "copiado": T("“{a}” copiado para “{p}”"),
                      "duplicado": T("Cópia criada: “{a}”"), "lixeira": T("“{a}” foi para a Lixeira")}
        else:
            textos = {"movido": T("{n} itens movidos para “{p}”"), "copiado": T("{n} itens copiados para “{p}”"),
                      "duplicado": T("{n} cópias criadas"), "lixeira": T("{n} itens foram para a Lixeira")}
        return textos[chave].format(a=nome_do_item(feitos[0]), n=num(len(feitos), 0),
                                    p=nome_do_item(destino) if destino else "")

    def copiar(self):
        if self.ativo and self.ativo.selecionados():
            sel = self.ativo.selecionados()
            area_definir(sel, False)
            self.aviso.mostrar(T("{n} itens copiados. Use Colar (Ctrl+V) na pasta de destino.", n=len(sel))
                               if len(sel) > 1 else T("“{a}” copiado. Use Colar (Ctrl+V) na pasta de destino.",
                                                      a=nome_do_item(sel[0])), segundos=5)

    def recortar(self):
        sel = self._mexiveis(self.ativo.selecionados()) if self.ativo else []
        if sel:
            area_definir(sel, True)
            self.aviso.mostrar(T("{n} itens recortados. Use Colar (Ctrl+V) na pasta de destino.", n=len(sel))
                               if len(sel) > 1 else T("“{a}” recortado. Use Colar (Ctrl+V) na pasta de destino.",
                                                      a=nome_do_item(sel[0])), segundos=5)

    def colar(self):
        destino = self.ativo.pasta_destino() if self.ativo else None
        if not destino:
            self.aviso.mostrar(T("Abra uma pasta pra colar dentro dela."), segundos=4)
            return
        caminhos, mover = area_ler()
        if caminhos:
            self.transferir(caminhos, destino, mover, limpar_area=mover)

    def transferir(self, caminhos, destino, mover, limpar_area=False):
        """Copia ou move os itens pra pasta destino, perguntando o que fazer com nomes repetidos."""
        if not destino or not os.path.isdir(destino):
            return
        caminhos = [c for c in dict.fromkeys(os.path.normpath(c) for c in caminhos) if os.path.lexists(c)]
        erros, plano = [], []
        for c in caminhos:
            nome = nome_do_item(c)
            e_pasta = os.path.isdir(c)
            if mover and self.e_raiz(c):
                erros.append(T("“{n}” é uma pasta da biblioteca e não pode ser movida.", n=nome))
                continue
            if e_pasta and dentro_de(destino, c):
                erros.append(T("Não dá pra colocar “{n}” dentro dela mesma.", n=nome))
                continue
            if mesmo_caminho(os.path.dirname(c), destino):
                if not mover:   # copiar pra mesma pasta = "gancho - cópia.stl"
                    plano.append((c, nome_de_copia(destino, nome, e_pasta), False))
                continue
            alvo = os.path.join(destino, nome)
            plano.append((c, alvo, os.path.lexists(alvo)))
        resolvido, para_todos = [], None
        restantes = sum(1 for p in plano if p[2])
        for c, alvo, conflito in plano:
            if not conflito:
                resolvido.append((c, alvo, False))
                continue
            restantes -= 1
            escolha = para_todos
            if escolha is None:
                dlg = DialogoConflito(self, c, alvo, restantes)
                if not dlg.exec():
                    self._erros(erros)
                    return
                escolha = dlg.escolha
                if dlg.para_todos:
                    para_todos = escolha
            if escolha == "pular":
                continue
            if escolha == "dois":
                resolvido.append((c, nome_livre(destino, nome_do_item(alvo), os.path.isdir(c)), False))
            else:
                resolvido.append((c, alvo, True))
        feitos = self._executar(resolvido, mover, erros) if resolvido else []
        if feitos:
            self._registrar(self._texto_feito("movido" if mover else "copiado", feitos, destino), self._ultimos_passos)
            if limpar_area and mover:
                QApplication.clipboard().clear()
        self._depois_de_mudar(selecionar=feitos)
        self._erros(erros)

    def _executar(self, resolvido, mover, erros):
        """Faz as cópias ou mudanças de lugar; devolve o que deu certo (os passos ficam em _ultimos_passos)."""
        self._ultimos_passos = passos = []
        feitos = []
        precisa_contar = [c for c, alvo, _s in resolvido
                          if not mover or os.path.splitdrive(_norm(c))[0] != os.path.splitdrive(_norm(alvo))[0]]
        total = sum(tamanho_de(c) for c in precisa_contar)
        prog = Progresso(self, T("Movendo…") if mover else T("Copiando…"), total, len(resolvido))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for c, alvo, substituir in resolvido:
                prog.texto(nome_do_item(c))
                try:
                    if substituir:
                        if mesmo_caminho(c, alvo):
                            continue
                        na_lixeira = para_lixeira(alvo)
                        if na_lixeira is None:
                            raise OSError(T("não deu pra mandar o antigo pra Lixeira"))
                        passos.append(("lixeira", alvo, na_lixeira))
                    if mover:
                        mover_item(c, alvo, prog)
                        passos.append(("movido", c, alvo))
                        self.mini.levar_cache(c, alvo)
                        for p in self.paineis:
                            p.caminho_mudou(c, alvo)
                    else:
                        copiar_item(c, alvo, prog)
                        passos.append(("copiado", alvo))
                        self.mini.levar_cache(c, alvo, copiar=True)
                    feitos.append(alvo)
                except Cancelado:
                    raise
                except OSError as ex:
                    erros.append(f"{nome_do_item(c)}: {ex.strerror or ex}")
        except Cancelado:
            pass
        finally:
            QApplication.restoreOverrideCursor()
            prog.fechar()
        return feitos

    def duplicar(self):
        sel = self._mexiveis(self.ativo.selecionados()) if self.ativo else []
        if not sel:
            return
        resolvido = [(c, nome_de_copia(os.path.dirname(c), nome_do_item(c), os.path.isdir(c)), False) for c in sel]
        erros = []
        feitos = self._executar(resolvido, False, erros)
        if feitos:
            self._registrar(self._texto_feito("duplicado", feitos), self._ultimos_passos)
        self._depois_de_mudar(selecionar=feitos)
        self._erros(erros)

    def mover_para(self, caminhos=None):
        caminhos = caminhos or (self.ativo.selecionados() if self.ativo else [])
        if not caminhos:
            return
        dlg = DialogoEscolherPasta(self, self.pastas.lista, len(caminhos))
        if dlg.exec() and dlg.resultado:
            destino, mover = dlg.resultado
            self.transferir(caminhos, destino, mover)

    def nova_pasta(self):
        p = self.ativo
        destino = p.pasta_destino() if p else None
        if not destino:
            self.aviso.mostrar(T("Abra uma pasta pra criar outra dentro dela."), segundos=4)
            return
        alvo = nome_livre(destino, T("Nova pasta"), True)
        try:
            os.mkdir(alvo)
        except OSError as ex:
            QMessageBox.warning(self, nome_app(), T("Não foi possível criar a pasta:") + f"\n{ex.strerror or ex}")
            return
        self._registrar(T("Pasta criada: “{n}”", n=nome_do_item(alvo)), [("criado", alvo)])
        self._depois_de_mudar(selecionar=[alvo])
        QTimer.singleShot(0, lambda: p.editar(alvo))

    def renomear_selecionado(self):
        sel = self.ativo.selecionados() if self.ativo else []
        if len(sel) == 1 and self._mexiveis(sel):
            self.ativo.editar(sel[0])

    def renomear(self, caminho, novo_nome):
        novo_nome = novo_nome.strip()
        if not caminho or not os.path.lexists(caminho) or self.e_raiz(caminho):
            return
        if novo_nome == nome_do_item(caminho):
            return
        erro = nome_invalido(novo_nome)
        if erro:
            QMessageBox.warning(self, T("Renomear"), erro)
            return
        if not os.path.isdir(caminho):
            ext_antiga = os.path.splitext(caminho)[1].lower()
            if ext_antiga and os.path.splitext(novo_nome)[1].lower() != ext_antiga:
                r = QMessageBox.question(self, T("Renomear"),
                                         T("Mudar a extensão pode fazer o arquivo não abrir mais. Mudar mesmo assim?"),
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                         QMessageBox.StandardButton.No)
                if r != QMessageBox.StandardButton.Yes:
                    return
        alvo = os.path.join(os.path.dirname(caminho), novo_nome)
        if os.path.lexists(alvo) and not mesmo_caminho(alvo, caminho):
            QMessageBox.warning(self, T("Renomear"), T("Já existe um item chamado “{n}” nesta pasta.", n=novo_nome))
            return
        try:
            os.rename(caminho, alvo)
        except OSError as ex:
            QMessageBox.warning(self, T("Renomear"), T("Não foi possível renomear:") + f"\n{ex.strerror or ex}")
            return
        self.mini.levar_cache(caminho, alvo)
        for p in self.paineis:
            p.caminho_mudou(caminho, alvo)
        self._registrar(T("Renomeado para “{n}”", n=novo_nome), [("movido", caminho, alvo)])
        self._depois_de_mudar(selecionar=[alvo])

    def excluir(self):
        sel = self.ativo.selecionados() if self.ativo else []
        if not sel:
            return
        mexe = self._mexiveis(sel)
        if not mexe:
            QMessageBox.information(self, nome_app(), T(
                "As pastas cadastradas não são apagadas por aqui. Pra tirar uma da biblioteca, use “Remover” "
                "na lista da esquerda (os arquivos continuam no PC)."))
            return
        pergunta = (T("Mandar “{n}” para a Lixeira?", n=nome_do_item(mexe[0])) if len(mexe) == 1
                    else T("Mandar {n} itens para a Lixeira?", n=num(len(mexe), 0)))
        caixa = QMessageBox(QMessageBox.Icon.Question, T("Excluir"), pergunta,
                            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        caixa.setInformativeText(T("Dá pra recuperar pela Lixeira do Windows ou com Desfazer (Ctrl+Z)."))
        caixa.button(QMessageBox.StandardButton.Yes).setText(T("Mandar para a Lixeira"))
        caixa.button(QMessageBox.StandardButton.No).setText(T("Cancelar"))
        caixa.setDefaultButton(QMessageBox.StandardButton.Yes)
        if caixa.exec() != QMessageBox.StandardButton.Yes:
            return
        passos, feitos, erros = [], [], []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for c in mexe:
                na_lixeira = para_lixeira(c)
                if na_lixeira is None:
                    erros.append(T("{n}: não deu pra mandar pra Lixeira", n=nome_do_item(c)))
                else:
                    passos.append(("lixeira", c, na_lixeira))
                    feitos.append(c)
        finally:
            QApplication.restoreOverrideCursor()
        if feitos:
            self._registrar(self._texto_feito("lixeira", feitos), passos)
        self._depois_de_mudar()
        self._erros(erros)

    def extrair(self, caminho):
        """Descompacta o .zip numa pasta com o mesmo nome, ao lado dele."""
        destino = nome_livre(os.path.dirname(caminho), os.path.splitext(nome_do_item(caminho))[0], True)
        prog = None
        try:
            with zipfile.ZipFile(caminho) as z:
                membros = [i for i in z.infolist() if "__macosx" not in i.filename.lower()]
                prog = Progresso(self, T("Extraindo…"), sum(i.file_size for i in membros), len(membros))
                os.mkdir(destino)
                QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                try:
                    for i in membros:
                        partes = [p for p in i.filename.replace("\\", "/").split("/") if p not in ("", ".", "..")]
                        partes = [re.sub(r'[<>:"|?*]', "_", p).rstrip(" .") or "_" for p in partes]
                        if not partes:
                            continue
                        alvo = os.path.join(destino, *partes)
                        if i.is_dir():
                            os.makedirs(alvo, exist_ok=True)
                            continue
                        os.makedirs(os.path.dirname(alvo), exist_ok=True)
                        prog.texto(partes[-1])
                        with z.open(i) as fo, open(alvo, "wb") as fd:
                            while True:
                                bloco = fo.read(4 << 20)
                                if not bloco:
                                    break
                                fd.write(bloco)
                                prog(len(bloco))
                finally:
                    QApplication.restoreOverrideCursor()
        except Cancelado:
            shutil.rmtree(destino, ignore_errors=True)
            self._depois_de_mudar()
            return
        except (OSError, zipfile.BadZipFile, RuntimeError) as ex:
            if os.path.isdir(destino):
                shutil.rmtree(destino, ignore_errors=True)
            QMessageBox.warning(self, nome_app(), T("Não foi possível extrair o arquivo:") + f"\n{ex}")
            return
        finally:
            if prog:
                prog.fechar()
        self._registrar(T("Extraído em “{n}”", n=nome_do_item(destino)), [("copiado", destino)])
        self._depois_de_mudar(selecionar=[destino])

    def desfazer(self):
        if not self.historico:
            self.aviso.mostrar(T("Nada para desfazer."), segundos=3)
            return
        descricao, passos = self.historico.pop()
        erros = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for passo in reversed(passos):
                try:
                    desfazer_passo(passo, self.mini)
                    if passo[0] == "movido":
                        for p in self.paineis:
                            p.caminho_mudou(passo[2], passo[1])
                except OSError as ex:
                    erros.append(str(ex.strerror or ex))
        finally:
            QApplication.restoreOverrideCursor()
        voltaram = [p[1] for p in passos if p[0] in ("movido", "lixeira")]
        self.aviso.mostrar(T("Desfeito: {d}", d=descricao), segundos=5)
        self._depois_de_mudar(selecionar=voltaram)
        self._erros(erros)

    # ================= detalhes =================
    def _selecao_mudou(self, painel):
        if painel is self.ativo:
            self._timer_detalhes.start()
            self._atualizar_botoes()
            self._atualizar_status()

    def _itens_selecionados(self):
        if self.ativo is None:
            return []
        return [(i.data(PAPEL_TIPO), i.data(Qt.ItemDataRole.UserRole)) for i in self.ativo.lista.selectedItems()
                if i.data(Qt.ItemDataRole.UserRole) and i.data(PAPEL_TIPO) in ("modelo", "pasta")]

    def _png(self, caminho):
        """A miniatura do modelo (QPixmap), ou None enquanto ela não chega."""
        return self.mini.pixmap(caminho) if self.mini.pedir(caminho, 1_000_000) else None

    def _acao_detalhe(self, botao):
        if not self._detalhe:
            return
        tipo, alvo = self._detalhe
        if tipo == "varios":
            todos = self._modelos_de(alvo)
            if botao in (1, 2) and todos and _confirmar_muitos(self, len(todos)):
                (self.abrir_pedido if botao == 1 else self.adicionar_pedido).emit(todos)
            elif botao == 4 and todos:
                abrir_no_fatiador(self, todos)
        elif tipo == "pasta":
            if botao == 1:
                self.ativo.entrar(alvo)
            elif botao == 2:
                modelos = modelos_dentro(alvo)
                if modelos and _confirmar_muitos(self, len(modelos)):
                    self.adicionar_pedido.emit(modelos)
            elif botao == 3:
                abrir_no_explorer(alvo)
        else:
            if botao == 1:
                self.abrir_pedido.emit([alvo])
            elif botao == 2:
                self.adicionar_pedido.emit([alvo])
            elif botao == 4:
                abrir_no_fatiador(self, [alvo])
            else:
                mostrar_na_pasta(alvo)

    @staticmethod
    def _vai_pro_fatiador(caminhos):
        return (sys.platform == "win32" and bool(caminhos)
                and all(c.lower().endswith(FORMATOS_FATIADOR) for c in caminhos))

    def _mostrar_detalhes(self):
        itens = self._itens_selecionados()
        self._detalhe_exemplos = set()
        self._detalhe_pastas = set()
        no_windows = sys.platform == "win32"
        self.det_b3.setVisible(no_windows)
        if len(itens) != 1 or itens[0][0] != "modelo":
            self._sem_previa()
        if not itens:
            self._detalhe = None
            for b in (self.det_b1, self.det_b2, self.det_b3):
                b.setEnabled(False)
            self.det_b1.setText(T("Abrir"))
            self.det_b2.setText(T("Adicionar à mesa"))
            self.det_b3.setText(T("Mostrar na pasta"))
            for b in (self.det_fat, self.det_b1, self.det_b2, self.det_b3):
                b.hide()
            self.det_img.setPixmap(QPixmap())
            self.det_img.setText(T("Selecione um modelo\npara ver os detalhes"))
            for lb in (self.det_nome, self.det_pasta, self.det_info, self.det_chip1, self.det_chip2):
                lb.setText("")
            self.det_chip1.hide()
            self.det_chip2.hide()
            return
        for b in (self.det_b1, self.det_b2, self.det_b3, self.det_fat):
            b.setEnabled(True)
        self.det_b1.show()
        self.det_b2.show()

        def linhas_html(pares):
            return ("<table cellspacing='0' cellpadding='3' width='100%'>" + "".join(
                f"<tr><td style='color:#8a9097; padding-right:12px'>{a}</td><td>{b}</td></tr>" for a, b in pares)
                + "</table>")

        def chips(a, b):
            self.det_chip1.setText(a)
            self.det_chip2.setText(b)
            self.det_chip1.setVisible(bool(a))
            self.det_chip2.setVisible(bool(b))

        if len(itens) > 1:   # vários selecionados
            caminhos = [c for _t, c in itens]
            self._detalhe = ("varios", caminhos)
            modelos = [c for t, c in itens if t == "modelo"]
            pastas = [c for t, c in itens if t == "pasta"]
            exemplos = modelos[:4]
            total = 0
            dentro = 0
            for c in modelos:
                try:
                    total += os.path.getsize(c)
                except OSError:
                    pass
            for pasta in pastas[:40]:
                qtd, ex, tam, _subs, _e = self.pastas.resumo.pedir(pasta) or (0, [], 0, 0, False)
                self._detalhe_pastas.add(pasta)
                dentro += qtd
                total += tam
                exemplos.extend(ex[:max(0, 4 - len(exemplos))])
            self._detalhe_exemplos = set(exemplos)
            self.det_img.setText("")
            self.det_img.setPixmap(pixmap_pasta([self._png(e) for e in exemplos[:4]], self._tam_previa()))
            self.det_nome.setText(T("{n} itens selecionados", n=num(len(itens), 0)))
            chips("", tamanho_legivel(total))
            self.det_pasta.setText("")
            pares = []
            if modelos:
                pares.append((T("Modelos 3D"), num(len(modelos), 0)))
            if pastas:
                pares.append((T("Pastas"), num(len(pastas), 0)
                              + (f" ({T('com {n} modelos', n=num(dentro, 0))})" if dentro else "")))
            self.det_info.setText(linhas_html(pares))
            self.det_b1.setText(T("Abrir juntos"))
            self.det_b2.setText(T("Adicionar à mesa"))
            self.det_fat.setVisible(not pastas and self._vai_pro_fatiador(modelos))
            self.det_b3.setVisible(False)
            return
        tipo, caminho = itens[0]
        self._detalhe = (tipo, caminho)
        self.det_nome.setText(nome_do_item(caminho))
        raiz = self.ativo.raiz_de(caminho) if self.ativo else None
        pasta = os.path.dirname(caminho)
        if raiz and dentro_de(pasta, raiz):
            rel = os.path.relpath(pasta, os.path.dirname(raiz))
            self.det_pasta.setText(rel.replace(os.sep, "  ›  "))
        else:
            self.det_pasta.setText(pasta)
        self.det_pasta.setToolTip(pasta)
        if tipo == "pasta":
            self.det_b1.setText(T("Entrar na pasta"))
            self.det_b2.setText(T("Adicionar todos à mesa"))
            self.det_b3.setText(T("Mostrar no Explorer"))
            self.det_fat.hide()
            qtd, exemplos, total, subs, _e = self.pastas.resumo.pedir(caminho) or (0, [], 0, 0, False)
            self._detalhe_pastas.add(caminho)
            self._detalhe_exemplos = set(exemplos)
            self.det_img.setText("")
            self.det_img.setPixmap(pixmap_pasta([self._png(e) for e in exemplos], self._tam_previa()))
            chips(T("Pasta"), tamanho_legivel(total))
            self.det_info.setText(linhas_html([(T("Modelos 3D"), num(qtd, 0)), (T("Subpastas"), num(subs, 0))]))
            return
        self.det_b1.setText(T("Abrir"))
        self.det_b2.setText(T("Adicionar à mesa"))
        self.det_b3.setText(T("Mostrar na pasta"))
        self.det_fat.setVisible(self._vai_pro_fatiador([caminho]))
        self._detalhe_exemplos = {caminho}
        self._pedir_previa(caminho)
        png = self._png(caminho)
        if png is not None:
            self.det_img.setText("")
            self.det_img.setPixmap(png.scaled(self._tam_previa(), self._tam_previa(), Qt.AspectRatioMode.KeepAspectRatio,
                                                       Qt.TransformationMode.SmoothTransformation))
        else:
            self.det_img.setPixmap(QPixmap())
            self.det_img.setText(T("Gerando miniatura…"))
        ext = os.path.splitext(caminho)[1].lstrip(".").upper()
        tamanho = ""
        pares = []
        try:
            st = os.stat(caminho)
            tamanho = tamanho_legivel(st.st_size)
        except OSError:
            st = None
        chips(ext, tamanho)
        info = self.mini.info(caminho)
        if info:
            d = info.get("dim", [0, 0, 0])
            pares.append((T("Dimensões"), f"{num(d[0])} × {num(d[1])} × {num(d[2])} mm"))
            pares.append((T("Triângulos"), num(info.get("tri", 0), 0)))
        if caminho.lower().endswith(".zip"):
            try:
                pares.append((T("Modelos 3D no arquivo"), str(len(modelos_no_zip(caminho)))))
            except Exception:
                pares.append((T("arquivo .zip ilegível"), ""))
        if st is not None:
            pares.append((T("Modificado em"), data_hora(st.st_mtime)))
        self.det_info.setText(linhas_html(pares))


class PreviaGirando(QOpenGLWidget):
    """O modelo selecionado, em 3D, girando no painel de detalhes. Arrastar gira com a mão; dois cliques abre."""
    abrir = Signal()

    def __init__(self, cor_atual):
        super().__init__()
        self.cor_atual = cor_atual
        self.yaw, self.pitch, self.zoom = -55.0, 24.0, 1.0
        self._dados = self._vbo = None
        self._raio = 1.0
        self._mouse = None
        self._pausa = 0.0
        self._ultimo = time.perf_counter()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._passo)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mostrar(self, v, n, raio):
        self._dados, self._raio, self.zoom = (v, n), max(raio, 1e-3), 1.0
        self.yaw, self.pitch, self._pausa = -55.0, 24.0, 0.0
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._ultimo = time.perf_counter()
        self._timer.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._timer.stop()

    def _passo(self):
        agora = time.perf_counter()
        dt, self._ultimo = min(0.1, agora - self._ultimo), agora
        if self._mouse is None and agora > self._pausa and self.window().isActiveWindow():
            self.yaw += 32.0 * dt
            self.update()

    def initializeGL(self):
        self.pintor = Pintor()
        self._vbo = None
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_MULTISAMPLE)
        gl.glEnable(gl.GL_NORMALIZE)

    def paintGL(self):
        if self._dados is not None and (self._vbo is None or self._vbo[2] is not self._dados):
            if self._vbo is not None:
                gl.glDeleteBuffers(2, self._vbo[0])
            self._vbo = (criar_vbo(*self._dados), len(self._dados[0]), self._dados)
        f = QColor(Tema.cor("#1d2023"))
        gl.glClearColor(f.redF(), f.greenF(), f.blueF(), 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        if self._vbo is None:
            return
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        dist = self._raio / math.sin(math.radians(16)) * 1.08 / self.zoom
        w, h = max(1, self.width()), max(1, self.height())
        if w < h:
            dist *= h / w
        olho = dist * np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
        proj = matriz_perspectiva(32, w / h, max(dist - self._raio * 1.5, dist * 0.02), dist + self._raio * 1.5)
        vis = matriz_olhar(olho, np.zeros(3), np.array([0.0, 0.0, 1.0]))
        gl.glMatrixMode(gl.GL_PROJECTION)
        gl.glLoadMatrixf(np.ascontiguousarray(proj.T, dtype=np.float32))
        gl.glMatrixMode(gl.GL_MODELVIEW)
        gl.glLoadMatrixf(np.ascontiguousarray(vis.T, dtype=np.float32))
        cor = self.cor_atual().getRgbF()[:3]
        if self.pintor.ok:
            self.pintor.usar_peca(cor, vis)
        else:
            gl.glEnable(gl.GL_LIGHTING)
            gl.glEnable(gl.GL_LIGHT0)
            gl.glEnable(gl.GL_COLOR_MATERIAL)
            gl.glColor3f(*cor)
        triangulos_vbo(self._vbo[0], self._vbo[1])
        if self.pintor.ok:
            gl.glUseProgram(0)

    def mousePressEvent(self, e):
        self._mouse = e.position()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._mouse is not None:
            d, self._mouse = e.position() - self._mouse, e.position()
            self.yaw -= d.x() * 0.6
            self.pitch = max(-89.0, min(89.0, self.pitch + d.y() * 0.6))
            self.update()

    def mouseReleaseEvent(self, _e):
        self._mouse = None
        self._pausa = time.perf_counter() + 2.5     # espera um pouco e volta a girar
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, _e):
        self.abrir.emit()

    def wheelEvent(self, e):
        self.zoom = max(0.5, min(6.0, self.zoom * 1.12 ** (e.angleDelta().y() / 120)))
        self.update()


class ListaArrastavel(QListWidget):
    """Lista da biblioteca rápida: os modelos podem ser arrastados direto para a mesa."""

    def __init__(self):
        super().__init__()
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)

    def mimeTypes(self):
        return ["text/uri-list"]

    def mimeData(self, itens):
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(i.data(Qt.ItemDataRole.UserRole)) for i in itens
                    if i.data(Qt.ItemDataRole.UserRole) and i.data(PAPEL_TIPO) == "modelo"])
        return md

    def supportedDropActions(self):
        return Qt.DropAction.CopyAction


class BibliotecaLateral(QWidget, NavegadorPastas):
    """Aba Biblioteca do painel lateral: escolher pasta e navegar pelas subpastas."""
    abrir_pedido = Signal(list)
    adicionar_pedido = Signal(list)
    MAX_ARQUIVOS = 1500

    def __init__(self, pastas, miniaturas):
        super().__init__()
        self.pastas = pastas
        self.mini = miniaturas
        self._carregada = False

        v = QVBoxLayout(self)
        v.setContentsMargins(4, 10, 4, 4)
        v.setSpacing(8)
        linha = QHBoxLayout()
        self.cmb_pasta = QComboBox()
        self.cmb_pasta.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cmb_pasta.setMinimumContentsLength(8)
        self.cmb_pasta.currentIndexChanged.connect(self._raiz_mudou)
        linha.addWidget(self.cmb_pasta, 1)
        b = QToolButton()
        b.setText("+")
        b.setObjectName("mais")
        b.setToolTip(T("Adicionar pasta à biblioteca…"))
        b.clicked.connect(self._adicionar_pasta_nova)
        linha.addWidget(b)
        v.addLayout(linha)
        linha = QHBoxLayout()
        self.b_voltar = QToolButton()
        self.b_voltar.setText("←")
        self.b_voltar.setObjectName("navegar")
        self.b_voltar.setToolTip(T("Voltar para a pasta anterior"))
        self.b_voltar.clicked.connect(self.voltar)
        linha.addWidget(self.b_voltar, 0, Qt.AlignmentFlag.AlignTop)
        self.lb_caminho = QLabel("")
        self.lb_caminho.setTextFormat(Qt.TextFormat.RichText)
        self.lb_caminho.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.lb_caminho.setWordWrap(True)
        self.lb_caminho.linkActivated.connect(self._caminho_clicado)
        linha.addWidget(self.lb_caminho, 1)
        v.addLayout(linha)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText(T("Buscar por nome…"))
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(self._busca_mudou)
        v.addWidget(self.busca)
        self.pilha = QStackedWidget()
        vazio = QLabel(T("Nenhuma pasta na biblioteca.\nClique em “+” para adicionar."))
        vazio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vazio.setObjectName("fraco")
        self.pilha.addWidget(vazio)
        self.lista = ListaArrastavel()
        self.lista.setObjectName("grade")
        self.lista.setViewMode(QListView.ViewMode.IconMode)
        self.lista.setMovement(QListView.Movement.Static)
        self.lista.setDragEnabled(True)         # (o Static desliga)
        self.lista.setResizeMode(QListView.ResizeMode.Adjust)
        self.lista.setWordWrap(True)
        self.lista.setIconSize(QSize(92, 92))
        self.lista.setGridSize(QSize(136, 140))
        self.lista.setUniformItemSizes(True)
        self.lista.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.lista.itemDoubleClicked.connect(self._duplo_clique)
        self.lista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self._menu)
        self.pilha.addWidget(self.lista)
        v.addWidget(self.pilha, 1)
        self.lb_qtd = QLabel("")
        self.lb_qtd.setObjectName("fraco")
        v.addWidget(self.lb_qtd)
        dica = QLabel(T("Dois cliques ou arraste para a mesa   ·   Botão direito: mais opções"))
        dica.setObjectName("fraco")
        dica.setWordWrap(True)
        v.addWidget(dica)

        self._iniciar_navegacao()
        self._ligar_atalhos_voltar()
        self.mini.pronta.connect(self._miniatura_chegou)
        self.mini.cache_limpo.connect(lambda: self._carregada and self.carregar())
        self.pastas.arquivos_mudaram.connect(lambda: self._carregada and self.carregar())
        self.pastas.mudaram.connect(self._pastas_mudaram)
        self._preencher_combo()

    def raiz_escolhida(self):
        return self.cmb_pasta.currentData()

    def _preencher_combo(self, escolher=None):
        atual = escolher or self.cmb_pasta.currentData()
        self.cmb_pasta.blockSignals(True)
        self.cmb_pasta.clear()
        if len(self.pastas.lista) > 1:
            self.cmb_pasta.addItem(T("Todas as pastas"), None)
        for p in self.pastas.lista:
            self.cmb_pasta.addItem(os.path.basename(p.rstrip("\\/")) or p, p)
            self.cmb_pasta.setItemData(self.cmb_pasta.count() - 1, p, Qt.ItemDataRole.ToolTipRole)
        i = self.cmb_pasta.findData(atual) if atual else -1
        self.cmb_pasta.setCurrentIndex(i if i >= 0 else 0)
        self.cmb_pasta.blockSignals(False)
        self.atual = self.raiz_escolhida()

    def _raiz_mudou(self, _i):
        self.atual = self.raiz_escolhida()
        self.busca.blockSignals(True)
        self.busca.clear()
        self.busca.blockSignals(False)
        self.carregar()

    def _pastas_mudaram(self):
        self._preencher_combo()
        if self._carregada:
            self.carregar()

    def _adicionar_pasta_nova(self):
        pasta = QFileDialog.getExistingDirectory(self, T("Adicionar pasta à biblioteca"))
        if pasta:
            pasta = self.pastas.adicionar(pasta)
            self._preencher_combo(escolher=pasta)
            self.carregar()

    def mostrar(self):
        if not self._carregada:
            self._carregada = True
            self.carregar()

    def carregar(self):
        if not self.pastas.lista:
            self.lista.clear()
            self.itens, self.pastas_itens = {}, {}
            self.pilha.setCurrentIndex(0)
            self.lb_qtd.setText("")
            self.lb_caminho.setText("")
            self.b_voltar.setEnabled(False)
            return
        self.pilha.setCurrentIndex(1)
        n = self._preencher()
        self._atualizar_botao_voltar()
        self.lb_caminho.setText(self._caminho_html())
        self.lb_qtd.setText(T("Modelos: {n}", n=num(n, 0)) if (n or self._em_busca) else "")

    def eventFilter(self, obj, ev):
        return self._filtro_voltar(obj, ev) or super().eventFilter(obj, ev)


class Carregando(QFrame):
    """Cartão com barra de progresso no meio da janela, enquanto um arquivo pesado abre."""

    def __init__(self, janela):
        super().__init__(janela)
        self.setObjectName("carregando")
        self.setFixedWidth(400)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(10)
        self.lb = QLabel("")
        self.lb.setObjectName("nome")
        v.addWidget(self.lb)
        self.lb2 = QLabel("")
        self.lb2.setObjectName("fraco")
        v.addWidget(self.lb2)
        self.barra = QProgressBar()
        self.barra.setTextVisible(False)
        self.barra.setFixedHeight(10)
        v.addWidget(self.barra)
        self.b = QPushButton(T("Cancelar"))
        v.addWidget(self.b, 0, Qt.AlignmentFlag.AlignRight)
        self.hide()

    def mostrar(self, nome, detalhe, i, n):
        self.lb.setText(self.lb.fontMetrics().elidedText(nome, Qt.TextElideMode.ElideMiddle, 350))
        self.lb2.setText(detalhe)
        self.barra.setRange(0, n if n > 1 else 0)     # um arquivo só: barra correndo
        self.barra.setValue(i)
        self.adjustSize()
        pai = self.parentWidget()
        self.move((pai.width() - self.width()) // 2, (pai.height() - self.height()) // 2)


class Interruptor(QCheckBox):
    """Caixa de marcar com cara de chavinha: texto à esquerda, chave à direita."""

    def __init__(self, texto=""):
        super().__init__(texto)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 56, 30)

    def minimumSizeHint(self):
        return QSize(120, 30)

    def hitButton(self, _pos):
        return True

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ligado, vivo = self.isChecked(), self.isEnabled()
        p.setPen(QColor(Tema.cor("#e6e8ea" if vivo else "#666666")))
        p.drawText(QRectF(0, 0, self.width() - 46, self.height()), Qt.AlignmentFlag.AlignVCenter,
                   self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width() - 48))
        r = QRectF(self.width() - 38, (self.height() - 20) / 2, 36, 20)
        if ligado and vivo:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(Tema.cor(COR_DESTAQUE)))
        else:
            p.setPen(QPen(QColor(Tema.cor("#5c6066")), 1.2))
            p.setBrush(QColor(Tema.cor("#1b1e21")))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("white") if ligado and vivo else QColor(Tema.cor("#8a9097")))
        p.drawEllipse(QPointF(r.right() - 10 if ligado else r.left() + 10, r.center().y()), 6.5, 6.5)
        if self.hasFocus():
            p.setPen(QPen(QColor(Tema.cor(COR_DESTAQUE)), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-2.5, -2.5, 2.5, 2.5), 12, 12)


class CabecaCartao(QPushButton):
    """Título de um cartão: ícone, nome e a setinha de abrir e fechar na direita."""

    def __init__(self, titulo, icone=None):
        super().__init__()
        self.titulo, self.icone = titulo, icone
        self.setObjectName("cab_cartao")
        self.setAccessibleName(titulo)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(38)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x = 0
        if self.icone:
            icone_mesa(self.icone).paint(p, QRect(0, (self.height() - 17) // 2, 17, 17))
            x = 27
        f = QFont(self.font())
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        cor = COR_DESTAQUE if self.underMouse() or self.hasFocus() else "#eceef0"
        p.setPen(QColor(Tema.cor(cor)))
        p.drawText(QRectF(x, 0, self.width() - x - 24, self.height()), Qt.AlignmentFlag.AlignVCenter, self.titulo)
        p.setPen(QPen(QColor(Tema.cor("#8a9097")), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        cx, cy = self.width() - 9, self.height() / 2
        pts = ((-4, -2), (0, 2), (4, -2)) if self.isChecked() else ((-2, -4), (2, 0), (-2, 4))
        p.drawPolyline([QPointF(cx + a, cy + b) for a, b in pts])


ESTILOS_TROCA = ("chave", "trilho", "botao")


def desenho_troca(estilo, ligado):
    """Miniatura de cada jeito de trocar de tela, para escolher nas Configurações."""
    w, h, k = 84, 52, 2
    pm = QPixmap(w * k, h * k)
    pm.setDevicePixelRatio(k)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    verde, cinza, claro = QColor(Tema.cor(COR_DESTAQUE)), QColor(Tema.cor("#3c4248")), QColor(Tema.cor("#8a9097"))
    p.setPen(QPen(verde if ligado else QColor(Tema.cor("#4a5057")), 1.4))
    p.setBrush(QColor(Tema.cor("#15171a")))
    p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 6, 6)
    p.setPen(Qt.PenStyle.NoPen)
    if estilo == "chave":
        p.setBrush(cinza)
        p.drawRoundedRect(QRectF(6, 6, 34, 9), 3, 3)
        p.setBrush(verde)
        p.drawRoundedRect(QRectF(6, 6, 17, 9), 3, 3)
        x0 = 6
    elif estilo == "trilho":
        p.setBrush(QColor(Tema.cor("#26292d")))
        p.drawRoundedRect(QRectF(4, 4, 15, h - 8), 3, 3)
        p.setBrush(verde)
        p.drawRoundedRect(QRectF(6.5, 7, 10, 10), 2.5, 2.5)
        p.setBrush(claro)
        p.drawRoundedRect(QRectF(6.5, 21, 10, 10), 2.5, 2.5)
        x0 = 24
    else:
        p.setBrush(verde)
        p.drawRoundedRect(QRectF(w - 32, 6, 26, 9), 3, 3)
        x0 = 6
    p.setBrush(cinza)
    lado = (w - 6 - x0 - 8) / 3
    for i in range(3):
        p.drawRoundedRect(QRectF(x0 + i * (lado + 4), 22, lado, 20), 3, 3)
    p.end()
    return QIcon(pm)


# ---------------------------------------------------------------------------
#  Janela principal
# ---------------------------------------------------------------------------
class Janela(QMainWindow):
    PAG_VISUALIZADOR, PAG_BIBLIOTECA = 0, 1

    def __init__(self):
        super().__init__()
        self.cfg = abrir_cfg()
        self.cena = Cena()
        self._ocupado = False
        self._arquivo_mesa = None
        self._leitura, self._contas = Trabalhos(1), Trabalhos(1)
        self.setWindowTitle(nome_app())
        self.resize(1360, 840)
        self.setAcceptDrops(True)

        self.visor = Visor(self.cena)
        self.visor.alterado.connect(self._atualizar_painel)
        self.visor.previa_mudou.connect(self._mostrar_medidas)
        self.visor.selecao_mudou.connect(self._atualizar_painel)
        self.visor.menu_pedido.connect(self._menu_contexto)
        self.visor.ferramenta_mudou.connect(self._atualizar_barra_mesa)
        self._montar_barra_mesa()

        self.pastas = Pastas(self.cfg)
        self.miniaturas = Miniaturas(lambda: self.visor.cor)

        # página Visualizador: mesa à esquerda, painel e trilho de ícones à direita
        self._controles_cena, self._controles_objeto = [], []
        self.bib_lateral = BibliotecaLateral(self.pastas, self.miniaturas)
        self.bib_lateral.abrir_pedido.connect(lambda c: self.abrir(c, substituir=True, trocar_pagina=False))
        self.bib_lateral.adicionar_pedido.connect(lambda c: self.abrir(c, substituir=False, trocar_pagina=False))
        self._lateral_aberta = True
        painel, trilho = self._montar_lateral()
        pag_vis = QWidget()
        lay = QHBoxLayout(pag_vis)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.div_lateral = QSplitter(Qt.Orientation.Horizontal)     # arrastar a divisa muda a largura do painel
        self.div_lateral.setObjectName("div_lateral")
        self.div_lateral.setChildrenCollapsible(False)
        self.div_lateral.setHandleWidth(5)
        self.div_lateral.addWidget(self.visor)
        self.div_lateral.addWidget(painel)
        self.div_lateral.setStretchFactor(0, 1)
        self.div_lateral.setStretchFactor(1, 0)
        largura = max(300, min(760, self.cfg.value("lateral_largura", 330, type=int)))
        self.div_lateral.setSizes([3000 - largura, largura])
        self.div_lateral.splitterMoved.connect(self._lateral_redimensionada)
        lay.addWidget(self.div_lateral, 1)
        lay.addWidget(trilho)

        # página Biblioteca
        self.biblioteca = Biblioteca(self.pastas, self.miniaturas)
        self.biblioteca.abrir_pedido.connect(lambda c: self.abrir(c, substituir=True))
        self.biblioteca.adicionar_pedido.connect(lambda c: self.abrir(c, substituir=False))
        self.biblioteca.config_pedida.connect(self._abrir_config_na_biblioteca)
        self.biblioteca.b_fechar_config.clicked.connect(lambda _=False: self._abrir_config_na_biblioteca(False))
        # tamanho das miniaturas: o controle fica nas Configurações, ligado ao da biblioteca
        sl = self.biblioteca.sl_tam
        self.sl_tam_cfg.setValue(sl.value())
        self.lb_tam.setText(f"{sl.value()} px")
        self.sl_tam_cfg.valueChanged.connect(lambda x: (sl.setValue(x), self.lb_tam.setText(f"{x} px")))
        self.biblioteca.tamanho_mudou.connect(lambda x: self.sl_tam_cfg.setValue(x))
        self.biblioteca.cache_mudou.connect(self.lb_cache.setText)
        self.biblioteca._mostrar_cache()

        self.paginas = QStackedWidget()
        self.paginas.addWidget(pag_vis)          # 0 = Visualizador
        self.paginas.addWidget(self.biblioteca)  # 1 = Biblioteca

        topo = QFrame()
        topo.setObjectName("topo")
        lt = QHBoxLayout(topo)
        lt.setContentsMargins(10, 6, 10, 6)
        esquerda = QWidget()
        le = QHBoxLayout(esquerda)
        le.setContentsMargins(0, 0, 0, 0)
        le.setSpacing(2)
        nome = QLabel(nome_app())
        nome.setObjectName("titulo")
        self.chave_vis, self.chave_bib = self._chave_tela(self.PAG_VISUALIZADOR), self._chave_tela(self.PAG_BIBLIOTECA)
        le.addWidget(self.chave_vis)
        nome.setContentsMargins(6, 0, 0, 0)
        le.addWidget(nome)
        self._nome_topo = nome
        le.addSpacing(10)
        sep = QFrame()
        sep.setObjectName("separador_mesa")
        sep.setFixedSize(1, 20)
        le.addWidget(sep)
        le.addSpacing(6)

        def cmd_topo(texto, icone, dica, funcao=None):
            b = QToolButton()
            b.setObjectName("topo_cmd")
            b.setText(texto)
            b.setIcon(icone_mesa(icone))
            b.setIconSize(QSize(16, 16))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setToolTip(dica)
            if funcao:
                b.clicked.connect(lambda _=False: funcao())
            le.addWidget(b)
            return b
        b_abrir = cmd_topo(T("Abrir"), "pasta", T("Abrir modelos, substituindo os da mesa (Ctrl+O)"),
                           self.abrir_dialogo)
        b_adicionar = cmd_topo(T("Adicionar à mesa"), "mais", T("Adicionar modelos à mesa, mantendo os atuais (Ctrl+I)"),
                               self.importar_dialogo)
        self.b_salvar = cmd_topo(T("Salvar mesa"), "salvar",
                                 T("Guardar a mesa com todas as peças no lugar, para continuar depois (Ctrl+S)"))
        self.b_salvar.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.b_salvar)
        a = menu.addAction(T("Salvar"), self.salvar_mesa)
        a.setShortcut(QKeySequence("Ctrl+S"))
        a.setShortcutVisibleInContextMenu(True)
        menu.addAction(T("Salvar como…"), lambda: self.salvar_mesa(True))
        self.b_salvar.setMenu(menu)
        self._controles_cena.append(self.b_salvar)
        self.b_exportar = cmd_topo(T("Exportar"), "colar", T("Salvar a mesa em STL, 3MF, OBJ ou PLY"))
        self.b_exportar.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.b_exportar)
        for fmt, texto in FORMATOS_EXPORTAR.items():
            a = menu.addAction(texto, lambda f=fmt: self.exportar(f))
            if fmt == "stl":
                a.setShortcut(QKeySequence("Ctrl+E"))
                a.setShortcutVisibleInContextMenu(True)
        self.b_exportar.setMenu(menu)
        self._controles_cena.append(self.b_exportar)
        # Abrir, Adicionar e Exportar só aparecem no Visualizador (na Biblioteca não servem para nada)
        self._topo_visualizador = [sep, b_abrir, b_adicionar, self.b_exportar]
        self._barra_topo = topo
        self.paginas.currentChanged.connect(self._pagina_mudou)
        lt.addWidget(esquerda)
        lt.addStretch(1)
        self.ir_bib = self._botao_ir(T("Ir para a Biblioteca"), "pasta", self.PAG_BIBLIOTECA)
        self.ir_vis = self._botao_ir(T("Ir para a mesa"), "cubo", self.PAG_VISUALIZADOR)
        lt.addWidget(self.ir_bib)

        # trilho da esquerda (um dos três jeitos de trocar de tela)
        self.trilho_tela = QFrame()
        self.trilho_tela.setObjectName("trilho_tela")
        self.trilho_tela.setFixedWidth(74)
        vt = QVBoxLayout(self.trilho_tela)
        vt.setContentsMargins(6, 8, 6, 8)
        vt.setSpacing(6)
        self.botoes_trilho = {}
        for texto, icone, pagina in ((T("Biblioteca"), "pasta", self.PAG_BIBLIOTECA), (T("Mesa"), "cubo", self.PAG_VISUALIZADOR)):
            b = QToolButton()
            b.setObjectName("item_trilho")
            b.setText(texto)
            b.setIcon(icone_mesa(icone))
            b.setIconSize(QSize(22, 22))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setFixedSize(62, 54)
            b.setToolTip(texto + "  (Ctrl+Tab)")
            b.clicked.connect(lambda _=False, pg=pagina: self._ir_para(pg))
            vt.addWidget(b)
            self.botoes_trilho[pagina] = b
        vt.addStretch(1)

        central = QWidget()
        vc = QVBoxLayout(central)
        vc.setContentsMargins(0, 0, 0, 0)
        vc.setSpacing(0)
        vc.addWidget(topo)
        vc.addWidget(self.paginas, 1)
        fora = QWidget()
        hf = QHBoxLayout(fora)
        hf.setContentsMargins(0, 0, 0, 0)
        hf.setSpacing(0)
        hf.addWidget(self.trilho_tela)
        hf.addWidget(central, 1)
        self.setCentralWidget(fora)
        self._aplicar_troca()
        self._atalho_troca = QShortcut(QKeySequence("Ctrl+Tab"), self)
        self._atalho_troca.setContext(Qt.ShortcutContext.WindowShortcut)
        self._atalho_troca.activated.connect(self._trocar_tela)

        dica = QLabel(T(
            "Esquerdo na peça: mover   ·   Direito: girar a mesa (clique: menu)   ·   Meio ou Shift: deslocar   ·   "
            "Roda: zoom   ·   F: ajustar à tela"))
        dica.setObjectName("fraco")
        self._dica_mouse, self._texto_dica = dica, dica.text()
        self.statusBar().addWidget(dica)        # os avisos aparecem por cima e depois a dica volta

        self._atalho(QKeySequence.StandardKey.Open, self.abrir_dialogo)
        self._atalho(QKeySequence("Ctrl+I"), self.importar_dialogo)
        self._atalho(QKeySequence("Ctrl+E"), self.exportar)
        self._atalho(QKeySequence("F"), lambda: self.visor.enquadrar(True))
        self._atalho(QKeySequence("M"), lambda: self._alternar_ferramenta("mover"))
        self._atalho(QKeySequence("R"), lambda: self._alternar_ferramenta("girar"))
        self._atalho(QKeySequence("S"), lambda: self._alternar_ferramenta("escala"))
        self._atalho(QKeySequence("D"), lambda: self._alternar_ferramenta("medir"))
        self._atalho(QKeySequence("L"), lambda: self._alternar_ferramenta("face"))
        self._atalho(QKeySequence("Ctrl+Shift+S"), self.separar_objeto)
        self._atalho(QKeySequence("Ctrl+J"), self.juntar_objetos)
        s = QShortcut(QKeySequence("Ctrl+A"), self.visor)
        s.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        s.activated.connect(self.selecionar_tudo)
        self.visor.face_escolhida.connect(self._deitar_face)
        self.visor.b_aviso_separar.clicked.connect(lambda _=False: self._separar_do_aviso())
        self._atalho(QKeySequence("Esc"), lambda: self.visor.definir_ferramenta(None))
        self._atalho([QKeySequence("Ctrl+Z")], self.desfazer)
        self._atalho([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")], self.refazer)
        self._atalho([QKeySequence("Delete")], self.remover_objeto)
        self._atalho(QKeySequence("F1"), self.mostrar_atalhos)

        self._carregando = Carregando(self)
        self._atalho(QKeySequence("Ctrl+S"), self.salvar_mesa)
        self.miniaturas.pronta.connect(self._icone_da_peca)
        QGuiApplication.styleHints().colorSchemeChanged.connect(lambda *_: self._aplicar_tema())
        self._carregar_cfg()
        self._atualizar_painel()

        # aviso de versão nova (só na versão do GitHub; a da loja se atualiza sozinha)
        self.atualizacoes = Atualizacoes()
        self.atualizacoes.resultado.connect(self._resultado_atualizacao)
        self._procura_manual = False
        self.lb_atualizacao = QLabel("")
        self.lb_atualizacao.setTextFormat(Qt.TextFormat.RichText)
        self.lb_atualizacao.linkActivated.connect(self._link_atualizacao)
        self.lb_atualizacao.hide()
        self.statusBar().addPermanentWidget(self.lb_atualizacao)
        QTimer.singleShot(4000, self._procurar_atualizacao_auto)

    # ---- aviso de atualização ----
    def _procurar_atualizacao_auto(self):
        if instalado_pela_loja() or not self.cfg.value("atualizacao_verificar", True, type=bool):
            return
        ultima = float(self.cfg.value("atualizacao_ultima", 0) or 0)
        if time.time() - ultima < 20 * 3600:   # no máximo uma consulta por dia
            conhecida = str(self.cfg.value("atualizacao_versao", "") or "")
            if conhecida:
                self._mostrar_aviso_atualizacao(conhecida, str(self.cfg.value("atualizacao_link", "") or LINK_GITHUB))
            return
        self._procura_manual = False
        self.atualizacoes.procurar()

    def procurar_atualizacao_agora(self):
        self._procura_manual = True
        self.statusBar().showMessage(T("Procurando atualizações…"), 5000)
        self.atualizacoes.procurar()

    def _resultado_atualizacao(self, r):
        manual, self._procura_manual = self._procura_manual, False
        if "erro" in r:
            if manual:
                QMessageBox.warning(self, nome_app(), T("Não foi possível procurar atualizações agora. "
                                                        "Confira a internet e tente de novo."))
            return
        self.cfg.setValue("atualizacao_ultima", time.time())
        nova = versao_mais_nova(r["versao"], VERSAO)
        self.cfg.setValue("atualizacao_versao", r["versao"] if nova else "")
        self.cfg.setValue("atualizacao_link", r["link"])
        if nova:
            if manual:
                self.cfg.setValue("atualizacao_ignorada", "")
            self._mostrar_aviso_atualizacao(r["versao"], r["link"])
            if manual:
                caixa = QMessageBox(QMessageBox.Icon.Information, nome_app(),
                                    T("O {nome} {v} já está disponível (você tem a {atual}).", nome=nome_app(),
                                      v=r["versao"], atual=VERSAO), parent=self)
                b = caixa.addButton(T("Baixar"), QMessageBox.ButtonRole.AcceptRole)
                caixa.addButton(T("Agora não"), QMessageBox.ButtonRole.RejectRole)
                caixa.exec()
                if caixa.clickedButton() is b:
                    QDesktopServices.openUrl(QUrl(r["link"]))
        else:
            self.lb_atualizacao.hide()
            if manual:
                QMessageBox.information(self, nome_app(), T("Você já está com a versão mais nova ({v}).", v=VERSAO))

    def _mostrar_aviso_atualizacao(self, versao, link):
        if not versao_mais_nova(versao, VERSAO) or str(self.cfg.value("atualizacao_ignorada", "")) == versao:
            self.lb_atualizacao.hide()
            return
        self._link_nova = link
        self._versao_nova = versao
        self.lb_atualizacao.setText(
            f"<a href='baixar' style='color:{COR_DESTAQUE}; text-decoration:none;'>"
            f"{T('{nome} {v} disponível · Baixar', nome=nome_app(), v=versao)}</a>"
            f"&nbsp;&nbsp;<a href='ignorar' style='color:#8a8f96; text-decoration:none;'>{T('Agora não')}</a>&nbsp;")
        self.lb_atualizacao.show()

    def _link_atualizacao(self, alvo):
        if alvo == "baixar":
            QDesktopServices.openUrl(QUrl(getattr(self, "_link_nova", LINK_GITHUB)))
        else:   # não avisa mais dessa versão (avisa de novo quando sair outra)
            self.cfg.setValue("atualizacao_ignorada", getattr(self, "_versao_nova", ""))
            self.lb_atualizacao.hide()

    # ---- montagem da tela ----
    def _atalho(self, tecla, funcao):
        a = QAction(self)
        if isinstance(tecla, list):
            a.setShortcuts(tecla)
        else:
            a.setShortcut(tecla)
        a.triggered.connect(funcao)
        self.addAction(a)

    def _no_visualizador(self):
        return self.paginas.currentIndex() == self.PAG_VISUALIZADOR

    def _alternar_ferramenta(self, k):
        if self._no_visualizador():
            self.visor.definir_ferramenta(None if self.visor.ferramenta == k else k)

    # ---- troca Biblioteca / Visualizador (três jeitos) ----
    def _chave_tela(self, aqui):
        """Chave com as duas telas; `aqui` é a tela onde esta cópia aparece."""
        w = QFrame()
        w.setObjectName("chave_tela")
        h = QHBoxLayout(w)
        h.setContentsMargins(3, 3, 3, 3)
        h.setSpacing(2)
        for texto, icone, pagina in ((T("Biblioteca"), "pasta", self.PAG_BIBLIOTECA),
                                     (T("Visualizador"), "cubo", self.PAG_VISUALIZADOR)):
            b = QToolButton()
            b.setObjectName("parte_chave")
            b.setText(" " + texto)
            b.setIcon(icone_mesa(icone + "_chave"))
            b.setIconSize(QSize(15, 15))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setCheckable(True)
            b.setChecked(pagina == aqui)
            b.setToolTip(texto + "  (Ctrl+Tab)")
            b.clicked.connect(lambda _=False, x=b, pg=pagina: (x.setChecked(pg == aqui), self._ir_para(pg)))
            h.addWidget(b)
        return w

    def _botao_ir(self, texto, icone, pagina):
        b = QToolButton()
        b.setObjectName("botao_ir")
        b.setText(" " + texto)
        b.setIcon(icone_mesa(icone))
        b.setIconSize(QSize(16, 16))
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        b.setToolTip("Ctrl+Tab")
        b.clicked.connect(lambda _=False: self._ir_para(pagina))
        return b

    def _aplicar_troca(self):
        estilo = str(self.cfg.value("troca_tela", "chave"))
        estilo = estilo if estilo in ESTILOS_TROCA else "chave"
        self.chave_vis.setVisible(estilo == "chave")
        self._nome_topo.setVisible(estilo != "chave")     # a chave fica no lugar do nome
        self.trilho_tela.setVisible(estilo == "trilho")
        self.ir_bib.setVisible(estilo == "botao")
        for w in (self.chave_bib, self.ir_vis):
            w.hide()
        self.biblioteca.definir_canto({"chave": self.chave_bib, "botao": self.ir_vis}.get(estilo),
                                      "esquerda" if estilo == "chave" else "direita")
        for pagina, b in self.botoes_trilho.items():
            b.setChecked(pagina == self.paginas.currentIndex())

    def _escolheu_troca(self, i):
        self.cfg.setValue("troca_tela", ESTILOS_TROCA[i])
        self._desenhar_trocas()
        self._aplicar_troca()

    def _desenhar_trocas(self):
        for i, estilo in enumerate(ESTILOS_TROCA):
            b = self.grupo_troca.button(i)
            b.setIcon(desenho_troca(estilo, b.isChecked()))

    def _trocar_tela(self):
        self._ir_para(self.PAG_BIBLIOTECA if self.paginas.currentIndex() == self.PAG_VISUALIZADOR
                      else self.PAG_VISUALIZADOR)

    # ---- Configurações também na Biblioteca ----
    def _abrir_config_na_biblioteca(self, abrir=None):
        B = self.biblioteca
        abrir = not B.lugar_config.isVisible() if abrir is None else abrir
        if abrir:
            B._mostrar_cache()
            B.lugar_config.layout().addWidget(self.pagina_config, 1)
            self.pagina_config.show()
            self._det_estava = B.det.isVisible()
            B.det.hide()
            B.lugar_config.show()
        elif B.lugar_config.isVisibleTo(B):
            B.lugar_config.hide()
            self._devolver_config()
            B.det.setVisible(getattr(self, "_det_estava", True))

    def _devolver_config(self):
        i = self._abas_lateral.index("config")
        if self.pilha_lateral.indexOf(self.pagina_config) < 0:
            atual = self.pilha_lateral.currentIndex()
            self.pilha_lateral.insertWidget(i, self.pagina_config)
            self.pilha_lateral.setCurrentIndex(self._aba_atual if atual != self._aba_atual else atual)

    def _pagina_mudou(self, pagina):
        if pagina == self.PAG_VISUALIZADOR:
            self._abrir_config_na_biblioteca(False)
        for pg, b in self.botoes_trilho.items():
            b.setChecked(pg == pagina)
        # na Biblioteca a barra de cima some e a janela sobe; a troca de tela fica no canto das abas
        self._barra_topo.setVisible(pagina == self.PAG_VISUALIZADOR)
        self._dica_mouse.setText(self._texto_dica if pagina == self.PAG_VISUALIZADOR else "")     # é sobre a mesa

    def _ir_para(self, pagina):
        self.paginas.setCurrentIndex(pagina)
        self.botoes_trilho[pagina].setChecked(True)
        if pagina == self.PAG_BIBLIOTECA:
            self.biblioteca.mostrar()

    @staticmethod
    def _rolavel(widget):
        r = QScrollArea()
        # listas com nomes compridos não podem alargar o painel (cortava a direita)
        for cmb in widget.findChildren(QComboBox):
            cmb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cmb.setMinimumContentsLength(6)
            cmb.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        r.setWidget(widget)
        r.setWidgetResizable(True)
        r.setFrameShape(QFrame.Shape.NoFrame)
        r.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return r

    @staticmethod
    def _spin(minimo, maximo, casas, sufixo, passo=1.0):
        sb = QDoubleSpinBox()
        sb.setRange(minimo, maximo)
        sb.setDecimals(casas)
        sb.setSuffix(sufixo)
        sb.setSingleStep(passo)
        sb.setKeyboardTracking(False)   # só aplica ao apertar Enter ou sair do campo
        sb.setAccelerated(True)
        # sem isso o campo pede espaço para "100000,00 mm" e o painel da direita corta
        sb.setMinimumWidth(64)
        sb.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return sb

    @staticmethod
    def _rotulo_eixo(texto, i):
        r, g, b = (int(c * 255) for c in CORES_EIXOS[i])
        lb = QLabel(texto)
        lb.setStyleSheet(f"color: rgb({r},{g},{b}); font-weight: bold; font-size: 14px;")
        lb.setFixedWidth(18)
        return lb

    # ---- painel da direita: trilho de ícones e as cinco abas ----
    def _montar_lateral(self):
        painel = QFrame()
        painel.setObjectName("lateral")
        painel.setMinimumWidth(300)
        painel.setMaximumWidth(760)
        v = QVBoxLayout(painel)
        v.setContentsMargins(14, 14, 12, 10)
        v.setSpacing(2)
        self.lb_nome = QLabel("")
        self.lb_nome.setObjectName("titulo_lateral")
        v.addWidget(self.lb_nome)
        self.lb_linha = QLabel("")
        self.lb_linha.setObjectName("fraco")
        self.lb_linha.setWordWrap(True)
        v.addWidget(self.lb_linha)
        v.addSpacing(8)
        self.pilha_lateral = QStackedWidget()
        abas = (("objeto", T("Objeto"), "cubo", self._montar_aba_objeto()),
                ("pecas", T("Peças na mesa"), "camadas", self._montar_aba_pecas()),
                ("biblioteca", T("Biblioteca rápida"), "pasta", self._montar_aba_biblioteca()),
                ("aparencia", T("Aparência"), "paleta", self._montar_aba_aparencia()),
                ("config", T("Configurações"), "engrenagem", self._montar_aba_configuracoes()))
        self._abas_lateral = [a[0] for a in abas]
        trilho = QFrame()
        trilho.setObjectName("trilho")
        trilho.setFixedWidth(58)
        vt = QVBoxLayout(trilho)
        vt.setContentsMargins(7, 12, 7, 12)
        vt.setSpacing(6)
        self.b_recolher = QToolButton()
        self.b_recolher.setObjectName("trilho")
        self.b_recolher.setIconSize(QSize(20, 20))
        self.b_recolher.setFixedSize(44, 36)
        self.b_recolher.clicked.connect(lambda _=False: self._mostrar_lateral(not self._lateral_aberta))
        vt.addWidget(self.b_recolher)
        risco = QFrame()
        risco.setObjectName("separador_mesa")
        risco.setFixedHeight(1)
        vt.addWidget(risco)
        self.grupo_trilho = QButtonGroup(self)
        for i, (chave, nome, icone, widget) in enumerate(abas):
            self.pilha_lateral.addWidget(widget)
            if chave == "config":
                self.pagina_config = widget
            b = QToolButton()
            b.setObjectName("trilho")
            b.setCheckable(True)
            b.setIcon(icone_mesa(icone))
            b.setIconSize(QSize(22, 22))
            b.setFixedSize(44, 44)
            b.setToolTip(nome)
            self.grupo_trilho.addButton(b, i)
            if chave == "config":
                vt.addStretch(1)
            vt.addWidget(b)
        self.grupo_trilho.idClicked.connect(self._clique_trilho)
        v.addWidget(self.pilha_lateral, 1)
        self.painel_lateral = painel
        inicial = self.cfg.value("aba_lateral", "objeto")
        aberta = self.cfg.value("lateral_aberta", True, type=bool)     # ler antes: abrir a aba grava "aberta"
        self._ir_aba_lateral(self._abas_lateral.index(inicial) if inicial in self._abas_lateral else 0)
        if not aberta:
            self._mostrar_lateral(False)
        return painel, trilho

    def _clique_trilho(self, i):
        self._ir_aba_lateral(i)

    def _mostrar_lateral(self, sim):
        self._lateral_aberta = sim
        self.painel_lateral.setVisible(sim)
        self.cfg.setValue("lateral_aberta", sim)
        self.b_recolher.setIcon(icone_mesa("recolher" if sim else "expandir"))
        self.b_recolher.setToolTip(T("Esconder o painel") if sim else T("Mostrar o painel"))
        self.grupo_trilho.setExclusive(sim)      # escondido: nenhum ícone fica aceso
        b = self.grupo_trilho.button(self.pilha_lateral.currentIndex())
        if b is not None:
            b.setChecked(sim)

    def _lateral_redimensionada(self, *_):
        self.cfg.setValue("lateral_largura", self.painel_lateral.width())

    def _ir_aba_lateral(self, i):
        self._aba_atual = i
        self.pilha_lateral.setCurrentIndex(i)
        self._mostrar_lateral(True)
        if self._abas_lateral[i] == "config" and hasattr(self, "biblioteca"):
            self.biblioteca._mostrar_cache()
        self.grupo_trilho.button(i).setChecked(True)
        chave = self._abas_lateral[i]
        self.cfg.setValue("aba_lateral", chave)
        if chave == "biblioteca":
            self.bib_lateral.mostrar()
        self._atualizar_cabecalho()

    def _atualizar_cabecalho(self):
        if not hasattr(self, "pilha_lateral") or not hasattr(self, "lista_objetos"):
            return
        aba = self._abas_lateral[self.pilha_lateral.currentIndex()]
        pecas, m = self.cena.pecas, self.sel
        nome_mesa = self.ed_nome_mesa.text().strip() if hasattr(self, "ed_nome_mesa") else ""
        dica = ""
        if aba == "objeto":
            secao = T("Objeto")
            nome = m.nome if m is not None else (T("Nenhum objeto selecionado") if pecas
                                                  else T("Nenhum arquivo aberto"))
            linha = (T("{i} de {n} peças na mesa", i=pecas.index(m) + 1, n=len(pecas))
                     if (m is not None and len(pecas) > 1) else "")
            dica = m.caminho if m is not None else ""
        elif aba == "pecas":
            secao = T("Peças na mesa")
            nome = (T("Mesa vazia") if not pecas else T("1 peça") if len(pecas) == 1
                    else T("{n} peças", n=len(pecas)))
            linha = nome_mesa
        elif aba == "biblioteca":
            secao, nome, linha = T("Biblioteca rápida"), "", T("Dois cliques ou arraste para a mesa")
        elif aba == "aparencia":
            secao, nome, linha = T("Aparência"), "", T("Vale para todos os modelos")
        else:
            secao, nome, linha = T("Configurações"), "", ""
        self.lb_nome.setText(secao)
        self.lb_linha.setText(nome + (f"   ·   {linha}" if nome and linha else linha))
        self.lb_linha.setVisible(bool(self.lb_linha.text()))
        self.lb_linha.setToolTip(dica)
        self.lb_linha.setVisible(bool(linha))

    def _cartao(self, titulo, chave, aberto=True, icone=None):
        """Cartão com título que abre e fecha (lembra como ficou)."""
        caixa = QFrame()
        caixa.setObjectName("cartao_lateral")
        v = QVBoxLayout(caixa)
        v.setContentsMargins(14, 3, 14, 3)
        v.setSpacing(0)
        cab = CabecaCartao(titulo, icone)
        corpo = QWidget()
        cl = QVBoxLayout(corpo)
        cl.setContentsMargins(0, 2, 0, 11)
        cl.setSpacing(9)
        aberto = self.cfg.value(f"cartao_{chave}", aberto, type=bool)

        def mudar(sim):
            corpo.setVisible(sim)
            self.cfg.setValue(f"cartao_{chave}", sim)
        cab.toggled.connect(mudar)
        cab.blockSignals(True)
        cab.setChecked(aberto)
        cab.blockSignals(False)
        mudar(aberto)
        v.addWidget(cab)
        v.addWidget(corpo)
        return caixa, cl

    @staticmethod
    def _pagina_com_rodape(conteudo, botoes):
        """Conteúdo que rola, com os botões principais sempre visíveis embaixo."""
        pagina = QWidget()
        pv = QVBoxLayout(pagina)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(8)
        pv.addWidget(Janela._rolavel(conteudo), 1)
        if botoes:
            rod = QFrame()
            rod.setObjectName("rodape_lateral")
            rv = QVBoxLayout(rod)
            rv.setContentsMargins(0, 10, 0, 0)
            rv.setSpacing(8)
            for b in botoes:
                if isinstance(b, QHBoxLayout):
                    rv.addLayout(b)
                else:
                    rv.addWidget(b)
            pv.addWidget(rod)
        return pagina

    def _montar_aba_objeto(self):
        conteudo = QWidget()
        v = QVBoxLayout(conteudo)
        v.setContentsMargins(0, 0, 4, 4)
        v.setSpacing(10)

        caixa, c = self._cartao(T("Posição"), "posicao", icone="mover")
        grade = QGridLayout()
        self.sb_pos = []
        for i in (0, 1):
            grade.addWidget(self._rotulo_eixo("XY"[i], i), 0, i * 2)
            sb = self._spin(-10000, 10000, 2, " mm", 1.0)
            sb.setToolTip(T("Posição do centro do objeto na mesa"))
            sb.valueChanged.connect(lambda val, i=i: self._mudou_posicao(i, val))
            grade.addWidget(sb, 0, i * 2 + 1)
            self.sb_pos.append(sb)
            self._controles_objeto.append(sb)
        grade.setColumnStretch(1, 1)
        grade.setColumnStretch(3, 1)
        c.addLayout(grade)
        b = QPushButton(T("Centralizar na mesa"))
        b.clicked.connect(self._centralizar)
        c.addWidget(b)
        self._controles_objeto.append(b)
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Tamanho"), "tamanho", icone="escala")
        grade = QGridLayout()
        self.sb_dim = []
        for i in range(3):
            grade.addWidget(self._rotulo_eixo("XYZ"[i], i), i, 0)
            sb = self._spin(0.01, 100000, 2, " mm", 1.0)
            sb.valueChanged.connect(lambda val, i=i: self._mudou_medida(i, val))
            grade.addWidget(sb, i, 1)
            self.sb_dim.append(sb)
            self._controles_objeto.append(sb)
        grade.addWidget(QLabel("%"), 3, 0)
        self.sb_pct = self._spin(0.1, 100000, 1, " %", 5.0)
        self.sb_pct.setToolTip(T("Escala em relação ao tamanho original"))
        self.sb_pct.valueChanged.connect(self._mudou_pct)
        grade.addWidget(self.sb_pct, 3, 1)
        self._controles_objeto.append(self.sb_pct)
        grade.setColumnStretch(1, 1)
        c.addLayout(grade)
        self.cb_prop = Interruptor(T("Escala uniforme"))
        self.cb_prop.setToolTip(T("Mantém a proporção entre X, Y e Z ao redimensionar"))
        self.cb_prop.setChecked(True)
        self.cb_prop.toggled.connect(self._mudou_proporcao)
        c.addWidget(self.cb_prop)
        self.lb_escala = QLabel("")
        self.lb_escala.setObjectName("fraco")
        c.addWidget(self.lb_escala)
        self.lb_aviso = QLabel("")
        self.lb_aviso.setObjectName("erro")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.hide()
        c.addWidget(self.lb_aviso)
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Rotação 90°"), "rotacao", icone="girar")
        grade = QGridLayout()
        for i in range(3):
            grade.addWidget(self._rotulo_eixo("XYZ"[i], i), i, 0)
            for j, (texto, graus) in enumerate((("↺  −90°", -90), ("↻  +90°", 90))):
                b = QPushButton(texto)
                b.clicked.connect(lambda _=False, e=i, gr=graus: self._girar(e, gr))
                grade.addWidget(b, i, 1 + j)
                self._controles_objeto.append(b)
        c.addLayout(grade)
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Informações do modelo"), "info", aberto=False, icone="ajuda")
        self.lb_info_modelo = QLabel("")
        self.lb_info_modelo.setTextFormat(Qt.TextFormat.RichText)
        self.lb_info_modelo.setWordWrap(True)
        c.addWidget(self.lb_info_modelo)
        v.addWidget(caixa)
        v.addStretch(1)

        botoes = []
        if sys.platform == "win32":
            b = QPushButton(T("Abrir no fatiador"))
            b.setObjectName("principal")
            b.setMinimumHeight(36)
            b.setToolTip(T("Manda as peças da mesa, já posicionadas, para o fatiador escolhido em Configurações"))
            b.clicked.connect(self.abrir_mesa_no_fatiador)
            self._controles_cena.append(b)
            botoes.append(b)
        b_rest = QPushButton(T("Redefinir transformações"))
        b_rest.setToolTip(T("Restaura tamanho e rotação originais do objeto selecionado"))
        b_rest.clicked.connect(self.redefinir)
        self._controles_objeto.append(b_rest)
        botoes.append(b_rest)
        return self._pagina_com_rodape(conteudo, botoes)

    def _montar_aba_pecas(self):
        pagina = QWidget()
        v = QVBoxLayout(pagina)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        self.lista_objetos = QListWidget()
        self.lista_objetos.setObjectName("lista_pecas")
        self.lista_objetos.setIconSize(QSize(40, 40))
        self.lista_objetos.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.lista_objetos.itemSelectionChanged.connect(self._lista_selecao)
        self.lista_objetos.itemChanged.connect(self._peca_marcada)
        v.addWidget(self.lista_objetos, 1)
        dica = QLabel(T("Desmarque uma peça para escondê-la na mesa. Ctrl + clique seleciona várias."))
        dica.setObjectName("fraco")
        dica.setWordWrap(True)
        v.addWidget(dica)
        caixa, c = self._cartao(T("Ocupação da mesa"), "ocupacao", icone="organizar")
        self.lb_ocupacao = QLabel("")
        self.lb_ocupacao.setObjectName("fraco")
        self.lb_ocupacao.setWordWrap(True)
        c.addWidget(self.lb_ocupacao)
        self.barra_ocupacao = QProgressBar()
        self.barra_ocupacao.setRange(0, 100)
        self.barra_ocupacao.setTextVisible(False)
        self.barra_ocupacao.setFixedHeight(8)
        c.addWidget(self.barra_ocupacao)
        v.addWidget(caixa)
        b_org = QPushButton(T("Organizar automaticamente"))
        b_org.setObjectName("principal")
        b_org.setMinimumHeight(36)
        b_org.setToolTip(T("Distribuir os objetos na mesa automaticamente"))
        b_org.clicked.connect(self.organizar)
        v.addWidget(b_org)
        linha = QHBoxLayout()
        linha.setSpacing(8)
        b_dup = QPushButton(T("Duplicar"))
        b_dup.setToolTip(T("Coloca uma cópia da peça selecionada na mesa"))
        b_dup.clicked.connect(self.duplicar_objeto)
        b_rem = QPushButton(T("Remover"))
        b_rem.setToolTip(T("Remover o objeto selecionado (Delete)"))
        b_rem.clicked.connect(self.remover_objeto)
        linha.addWidget(b_dup)
        linha.addWidget(b_rem)
        v.addLayout(linha)
        linha = QHBoxLayout()
        linha.setSpacing(8)
        self.b_separar = QPushButton(icone_mesa("separar"), T("Separar"))
        self.b_separar.setToolTip(T("Separar em partes") + "  (Ctrl+Shift+S)")
        self.b_separar.clicked.connect(lambda _=False: self.separar_objeto())
        self.b_juntar = QPushButton(icone_mesa("juntar"), T("Juntar"))
        self.b_juntar.setToolTip(T("Juntar peças selecionadas") + "  (Ctrl+J)")
        self.b_juntar.clicked.connect(lambda _=False: self.juntar_objetos())
        linha.addWidget(self.b_separar)
        linha.addWidget(self.b_juntar)
        v.addLayout(linha)
        self._controles_cena.append(b_org)
        self._controles_objeto += [b_dup, b_rem, self.b_separar]
        return pagina

    def _montar_aba_biblioteca(self):
        pagina = QWidget()
        v = QVBoxLayout(pagina)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        v.addWidget(self.bib_lateral, 1)
        b = QPushButton(T("Abrir a Biblioteca completa"))
        b.clicked.connect(lambda: self._ir_para(self.PAG_BIBLIOTECA))
        v.addWidget(b)
        return pagina

    def _montar_aba_aparencia(self):
        conteudo = QWidget()
        v = QVBoxLayout(conteudo)
        v.setContentsMargins(0, 0, 4, 4)
        v.setSpacing(10)

        caixa, c = self._cartao(T("Cor dos modelos"), "cor", icone="paleta")
        linha = QHBoxLayout()
        linha.setSpacing(8)
        for cor in ("#4fc3f7", "#00ae9b", "#f08a3c", "#e6e6e6", "#9b6bff", "#e25563"):
            b = QToolButton()
            b.setFixedSize(28, 28)
            b.setToolTip(cor.upper())
            b.setStyleSheet(f"QToolButton {{ background: {cor}; border: 2px solid #2a2e33; border-radius: 14px; }}"
                            f"QToolButton:hover {{ border-color: white; }}")
            b.clicked.connect(lambda _=False, cr=cor: self._cor_rapida(cr))
            linha.addWidget(b)
        linha.addStretch(1)
        c.addLayout(linha)
        self.b_cor = QPushButton("")
        self.b_cor.setToolTip(T("Outra cor…"))
        self.b_cor.clicked.connect(self._escolher_cor)
        c.addWidget(self.b_cor)
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Exibição"), "exibicao", icone="cubo")
        c.addWidget(QLabel(T("Modo de renderização")))
        self.cmb_modo = QComboBox()
        self.cmb_modo.addItems([T("Sólido"), T("Wireframe"), T("Sólido + wireframe")])
        self.cmb_modo.currentIndexChanged.connect(self._mudou_modo)
        c.addWidget(self.cmb_modo)
        self.cb_mesa = Interruptor(T("Exibir mesa"))
        self.cb_mesa.setChecked(True)
        self.cb_mesa.toggled.connect(self._mudou_mostrar_mesa)
        c.addWidget(self.cb_mesa)
        self.cb_medidor = Interruptor(T("Mostrar triângulos e FPS"))
        self.cb_medidor.setChecked(self.cfg.value("medidor", False, type=bool))
        self.cb_medidor.toggled.connect(lambda sim: (self.cfg.setValue("medidor", sim), self.visor.mostrar_medidor(sim)))
        c.addWidget(self.cb_medidor)
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Mesa da impressora"), "mesa", icone="camadas")
        c.addWidget(QLabel(T("Nome da mesa")))
        self.ed_nome_mesa = QLineEdit()
        self.ed_nome_mesa.setPlaceholderText(T("Minha impressora"))
        self.ed_nome_mesa.setMaxLength(60)
        self.ed_nome_mesa.textChanged.connect(self._mudou_nome_mesa)
        c.addWidget(self.ed_nome_mesa)
        c.addWidget(QLabel(T("Tamanho")))
        grade = QGridLayout()
        self.sb_mesa = []
        for i, eixo in enumerate((T("Largura (X)"), T("Profundidade (Y)"), T("Altura (Z)"))):
            grade.addWidget(QLabel(eixo), i, 0)
            sb = self._spin(10, 5000, 0, " mm", 5)
            sb.valueChanged.connect(lambda val, i=i: self._mudou_mesa(i, val))
            grade.addWidget(sb, i, 1)
            self.sb_mesa.append(sb)
        grade.setColumnStretch(1, 1)
        c.addLayout(grade)
        v.addWidget(caixa)
        v.addStretch(1)

        b = QPushButton(T("Voltar ao padrão"))
        b.setToolTip(T("Cor, modo de exibição e mesa voltam como vieram no programa"))
        b.clicked.connect(self._aparencia_padrao)
        return self._pagina_com_rodape(conteudo, [b])

    @staticmethod
    def _linha_config(c, titulo, controle, descricao=""):
        """Uma linha das Configurações: nome (e explicação) à esquerda, controle à direita."""
        h = QHBoxLayout()
        h.setSpacing(12)
        t = QVBoxLayout()
        t.setSpacing(1)
        lb = QLabel(titulo)
        lb.setWordWrap(True)
        t.addWidget(lb)
        fraco = None
        if descricao is not None and descricao != "":
            fraco = QLabel(descricao)
            fraco.setObjectName("fraco")
            fraco.setWordWrap(True)
            t.addWidget(fraco)
        h.addLayout(t, 1)
        if controle is not None:
            if isinstance(controle, QComboBox):
                controle.setMinimumWidth(150)
            h.addWidget(controle, 0, Qt.AlignmentFlag.AlignVCenter)
        c.addLayout(h)
        return fraco

    def _montar_aba_configuracoes(self):
        conteudo = QWidget()
        v = QVBoxLayout(conteudo)
        v.setContentsMargins(0, 0, 4, 4)
        v.setSpacing(10)

        caixa, c = self._cartao(T("Programa"), "programa", icone="janela")
        self.cmb_idioma = QComboBox()
        for codigo, nome in idiomas.IDIOMAS.items():
            self.cmb_idioma.addItem(nome, codigo)
        self.cmb_idioma.setCurrentIndex(max(0, self.cmb_idioma.findData(idiomas.atual())))
        self.cmb_idioma.currentIndexChanged.connect(self._mudou_idioma)
        self._linha_config(c, T("Idioma"), self.cmb_idioma)
        self.cmb_tema = QComboBox()
        for chave, texto in (("sistema", T("Seguir o Windows")), ("escuro", T("Escuro")), ("claro", T("Claro"))):
            self.cmb_tema.addItem(texto, chave)
        self.cmb_tema.setCurrentIndex(max(0, self.cmb_tema.findData(str(self.cfg.value("tema", "sistema")))))
        self.cmb_tema.currentIndexChanged.connect(self._mudou_tema)
        self._linha_config(c, T("Tema"), self.cmb_tema)
        self._linha_config(c, T("Trocar entre Biblioteca e Visualizador"), None, T("Também com Ctrl+Tab"))
        h = QHBoxLayout()
        h.setSpacing(6)
        self.grupo_troca = QButtonGroup(self)
        atual = str(self.cfg.value("troca_tela", "chave"))
        for i, (estilo, texto) in enumerate(zip(ESTILOS_TROCA, (T("Chave"), T("Trilho"), T("Botão")))):
            b = QToolButton()
            b.setObjectName("opcao_troca")
            b.setText(texto)
            b.setIconSize(QSize(68, 42))
            b.setMinimumWidth(70)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setChecked(estilo == atual or (i == 0 and atual not in ESTILOS_TROCA))
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self.grupo_troca.addButton(b, i)
            h.addWidget(b)
        self.grupo_troca.idClicked.connect(self._escolheu_troca)
        self._desenhar_trocas()
        c.addLayout(h)
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Biblioteca"), "cfg_biblioteca", icone="pasta")
        self.lb_tam = QLabel("")
        self.lb_tam.setObjectName("fraco")
        self._linha_config(c, T("Tamanho das miniaturas"), self.lb_tam)
        self.sl_tam_cfg = QSlider(Qt.Orientation.Horizontal)
        self.sl_tam_cfg.setRange(48, 256)
        self.sl_tam_cfg.setSingleStep(16)
        self.sl_tam_cfg.setPageStep(32)
        self.sl_tam_cfg.setToolTip(T("Tamanho das miniaturas (Ctrl + roda do mouse)"))
        c.addWidget(self.sl_tam_cfg)
        cb = Interruptor(T("Prévia girando"))
        cb.setToolTip(T("Prévia girando na Biblioteca"))
        cb.setChecked(self.cfg.value("previa_girando", True, type=bool))
        cb.toggled.connect(self._mudou_previa)
        c.addWidget(cb)
        b = QPushButton(T("Limpar"))
        b.setToolTip(T("Apaga as miniaturas salvas. Elas são geradas de novo quando necessário."))
        b.clicked.connect(lambda _=False: self.biblioteca.limpar_cache())
        self.lb_cache = self._linha_config(c, T("Miniaturas guardadas"), b, "…")
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Fatiador (impressão 3D)"), "fatiador", icone="camadas")
        lin = QHBoxLayout()
        self.cmb_fatiador = QComboBox()
        instalados = fatiadores_instalados()
        for n in FATIADORES_NOMES:
            self.cmb_fatiador.addItem(n + ("" if n in instalados else "  " + T("(não encontrado)")), n)
        nome_f, exe_f = ler_fatiador()
        if nome_f not in FATIADORES_NOMES:
            self.cmb_fatiador.addItem(nome_f, nome_f)
        self.cmb_fatiador.setCurrentIndex(max(0, self.cmb_fatiador.findData(nome_f)))
        self.cmb_fatiador.currentIndexChanged.connect(
            lambda _=0: gravar_fatiador(self.cmb_fatiador.currentData(), ""))
        lin.addWidget(self.cmb_fatiador, 1)
        b = QPushButton(T("Procurar…"))
        b.clicked.connect(self._procurar_fatiador)
        lin.addWidget(b)
        c.addLayout(lin)
        lb = QLabel(T("O botão direito num modelo ganha “Abrir no fatiador”."))
        lb.setObjectName("fraco")
        lb.setWordWrap(True)
        c.addWidget(lb)
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Sistema"), "sistema", icone="engrenagem")
        b = QPushButton(T("Definir"))
        b.setObjectName("destaque")
        b.clicked.connect(self.registrar_padrao)
        self._linha_config(c, T("Usar como visualizador padrão"), b, T("Abre .stl, .3mf, .obj e .ply com dois cliques"))
        if not instalado_pela_loja():   # a versão da loja é atualizada pela própria loja
            cb = Interruptor(T("Procurar atualizações ao abrir"))
            cb.setToolTip(T("Só consulta o GitHub para ver se há versão nova; nenhum dado seu é enviado."))
            cb.setChecked(self.cfg.value("atualizacao_verificar", True, type=bool))
            cb.toggled.connect(lambda sim: self.cfg.setValue("atualizacao_verificar", sim))
            c.addWidget(cb)
        b = QPushButton(T("Ver"))
        b.setToolTip("F1")
        b.clicked.connect(self.mostrar_atalhos)
        self._linha_config(c, T("Atalhos do teclado"), b)
        v.addWidget(caixa)

        caixa, c = self._cartao(T("Sobre"), "sobre", icone="ajuda")
        linha = QHBoxLayout()
        linha.setSpacing(6)
        if not instalado_pela_loja():
            b = QPushButton(T("Procurar atualização"))
            b.clicked.connect(self.procurar_atualizacao_agora)
            linha.addWidget(b)
        b = QPushButton(T("Detalhes"))
        b.clicked.connect(self.mostrar_sobre)
        linha.addWidget(b)
        self._linha_config(c, f"{nome_app()} {VERSAO}", None)
        c.addLayout(linha)
        v.addWidget(caixa)
        v.addStretch(1)
        return self._pagina_com_rodape(conteudo, [])

    # ---- ações do painel da direita ----
    def _peca_marcada(self, item):
        linha = self.lista_objetos.row(item)
        if 0 <= linha < len(self.cena.pecas):
            self.cena.pecas[linha].oculto = item.checkState() != Qt.CheckState.Checked
            self.visor.update()

    def duplicar_objeto(self):
        m = self.sel
        if m is None:
            return
        novo = Modelo(m.original, m.caminho, m.nome, m.nomes_partes, m.rotulos)
        novo._partes = m._partes
        novo.suaves = m.suaves
        novo.definir(R=m.R.copy(), S=m.S.copy())
        self.cena.registrar()
        self.cena.adicionar(novo)
        self._refazer_tela()

    def _cor_rapida(self, cor):
        self.visor.cor = QColor(cor)
        self.cfg.setValue("cor", cor)
        self._pintar_botao_cor()
        self.visor.update()
        self.miniaturas.recolorir()
        self._atualizar_painel()

    def _mudou_previa(self, sim):
        self.cfg.setValue("previa_girando", sim)
        self.biblioteca._previa_de = None
        self.biblioteca._mostrar_detalhes()

    def _mudou_tema(self, _i):
        self.cfg.setValue("tema", self.cmb_tema.currentData())
        self._aplicar_tema()

    def _aplicar_tema(self):
        """Troca as cores na hora, sem fechar o programa."""
        if not Tema.escolher(str(self.cfg.value("tema", "sistema"))):
            return
        aplicar_tema(QApplication.instance())
        renovar_icones()
        self._pintar_botao_cor()
        self._desenhar_trocas()
        for q in self.biblioteca.paineis + [self.bib_lateral]:
            q._icone_pasta = icone_miniatura(pixmap_pasta([]))
            q._pastas_sujas.update(q.pastas_itens)
            q._timer_pastas.start()
        self.biblioteca._preencher_favoritos()
        self.biblioteca._mostrar_detalhes()
        self._atualizar_painel()
        self.visor.update()

    def _mudou_nome_mesa(self, texto):
        self.cfg.setValue("mesa_nome", texto.strip())
        self._atualizar_ocupacao()
        self._atualizar_cabecalho()

    def _aparencia_padrao(self):
        self._cor_rapida("#4fc3f7")
        self.cmb_modo.setCurrentIndex(0)
        self.cb_mesa.setChecked(True)
        for sb, valor in zip(self.sb_mesa, MESA_PADRAO):
            sb.setValue(valor)
        self.ed_nome_mesa.setText("")

    def _atualizar_ocupacao(self):
        if not hasattr(self, "barra_ocupacao"):
            return
        pecas = [m for m in self.cena.pecas if not getattr(m, "oculto", False)]
        area = sum(float(m.dim[0]) * float(m.dim[1]) for m in pecas)
        mesa = max(1.0, float(self.visor.mesa[0]) * float(self.visor.mesa[1]))
        pct = int(round(min(100.0, 100.0 * area / mesa)))
        self.barra_ocupacao.setValue(pct)
        nome = self.ed_nome_mesa.text().strip() if hasattr(self, "ed_nome_mesa") else ""
        medidas = f"{num(self.visor.mesa[0], 0)} × {num(self.visor.mesa[1], 0)} mm"
        texto = T("Ocupam {p}% da mesa ({m})", p=pct, m=medidas)
        self.lb_ocupacao.setText(f"<b>{nome}</b><br>{texto}" if nome else texto)

    def _procurar_fatiador(self):
        r = localizar_fatiador(self)
        if r is None:
            return
        nome = r[0]
        if self.cmb_fatiador.findData(nome) < 0:
            self.cmb_fatiador.addItem(nome, nome)
        self.cmb_fatiador.blockSignals(True)
        self.cmb_fatiador.setCurrentIndex(self.cmb_fatiador.findData(nome))
        self.cmb_fatiador.blockSignals(False)

    # ---- janela "Atalhos" ----
    ATALHOS = (
        ("Visualizador", (
            ("Ctrl+O", "Abrir"), ("Ctrl+I", "Adicionar à mesa"), ("Ctrl+S", "Salvar mesa"), ("Ctrl+E", "Exportar"),
            ("Ctrl+Z / Ctrl+Y", "Desfazer / refazer"), ("Del", "Remover o objeto selecionado"),
            ("M · R · S", "Mover · girar · escalar"), ("D", "Medir"), ("L", "Face na mesa"),
            ("Ctrl + clique · Ctrl+A", "Selecionar várias peças · todas"),
            ("Ctrl+Shift+S · Ctrl+J", "Separar em partes · juntar peças"), ("F", "Ajustar à tela"),
            ("Esc", "Soltar a ferramenta"), ("Esquerdo na peça", "Arrastar: mover a peça"),
            ("Botão direito", "Arrastar: girar a mesa · clique: menu"),
            ("Botão do meio · Shift + arrastar", "Deslocar a vista"), ("Roda do mouse", "Zoom"))),
        ("Biblioteca", (
            ("Ctrl+Tab", "Trocar entre Biblioteca e Visualizador"), ("Ctrl+C · Ctrl+X · Ctrl+V", "Copiar · recortar · colar"), ("Ctrl+D", "Duplicar"), ("F2", "Renomear"),
            ("Del", "Mandar para a Lixeira"), ("Ctrl+Z", "Desfazer"), ("Ctrl+Shift+N", "Nova pasta"),
            ("Ctrl+A", "Selecionar tudo"), ("Ctrl / Shift + clique", "Selecionar vários"),
            ("Enter · duplo clique", "Abrir"), ("Backspace", "Voltar uma pasta"), ("Alt+← · Alt+→", "Voltar · avançar"), ("F5", "Atualizar"),
            ("Ctrl+T · Ctrl+W", "Nova aba · fechar aba"), ("F6", "Próxima janela"),
            ("Ctrl + clique na pasta", "Abrir na próxima janela"), ("Arrastar · Ctrl + arrastar", "Mover · copiar"),
            ("Dois cliques na aba", "Janela em tela cheia"), ("Ctrl + roda do mouse", "Tamanho das miniaturas"))),
    )

    def mostrar_atalhos(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(T("Atalhos do teclado"))
        v = QVBoxLayout(dlg)
        linha = QHBoxLayout()
        linha.setSpacing(24)
        for titulo, itens in self.ATALHOS:
            g = QGroupBox(T(titulo))
            grade = QGridLayout(g)
            grade.setHorizontalSpacing(16)
            for i, (tecla, texto) in enumerate(itens):
                lb = QLabel(f"<b>{T(tecla)}</b>")
                lb.setStyleSheet(f"color: {COR_DESTAQUE};")
                grade.addWidget(lb, i, 0)
                grade.addWidget(QLabel(T(texto)), i, 1)
            grade.setColumnStretch(1, 1)
            linha.addWidget(g, 0, Qt.AlignmentFlag.AlignTop)
        v.addLayout(linha)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(dlg.reject)
        v.addWidget(botoes)
        dlg.exec()

    # ---- janela "Sobre" ----
    def mostrar_sobre(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(T("Sobre o {nome}", nome=nome_app()))
        v = QVBoxLayout(dlg)
        v.setContentsMargins(24, 20, 24, 16)
        v.setSpacing(10)
        icone = caminho_recurso("icone.ico")
        if icone and os.path.exists(icone):
            lb_ic = QLabel()
            lb_ic.setPixmap(QIcon(icone).pixmap(72, 72))
            lb_ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
            v.addWidget(lb_ic)
        titulo = QLabel(f"<b style='font-size:16pt'>{nome_app()}</b><br>{T('Versão {v}', v=VERSAO)}")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(titulo)
        texto = QLabel(
            T("Criado por {autor}", autor=f"<b>{AUTOR}</b>") + "<br><br>"
            + f"<a href='{LINK_GITHUB}'>{T('Código-fonte no GitHub')}</a><br>"
            + f"<a href='{LINK_KOFI}'>{T('Apoie o projeto no Ko-fi')}</a><br><br>"
            + f"<span style='color:gray'>{T('Programa gratuito e de código aberto, sob a licença MIT.')}<br>"
            + f"© 2026 {AUTOR}</span>")
        texto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        texto.setTextFormat(Qt.TextFormat.RichText)
        texto.setOpenExternalLinks(True)
        texto.setWordWrap(True)
        v.addWidget(texto)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(dlg.reject)
        v.addWidget(botoes)
        dlg.setMinimumWidth(340)
        dlg.exec()

    # ---- idioma ----
    def _mudou_idioma(self, _i):
        codigo = self.cmb_idioma.currentData()
        self.cfg.setValue("idioma", codigo)
        anterior = idiomas.atual()
        idiomas.definir(codigo)      # a pergunta já aparece no idioma novo
        caixa = QMessageBox(self)
        caixa.setWindowTitle(T("Idioma"))
        caixa.setText(T("O novo idioma será aplicado quando o programa for reiniciado."))
        b_agora = caixa.addButton(T("Reiniciar agora"), QMessageBox.ButtonRole.AcceptRole)
        caixa.addButton(T("Depois"), QMessageBox.ButtonRole.RejectRole)
        caixa.exec()
        idiomas.definir(anterior)    # o resto da janela continua como está até reiniciar
        if caixa.clickedButton() is b_agora:
            argumentos = [] if getattr(sys, "frozen", False) else [os.path.abspath(sys.argv[0])]
            if QProcess.startDetached(sys.executable, argumentos):
                self.close()
                QApplication.quit()

    # ---- visualizador padrão do Windows ----
    def registrar_padrao(self):
        if sys.platform != "win32":
            QMessageBox.information(self, nome_app(), T("Esta opção só está disponível no Windows."))
            return
        if instalado_pela_loja():
            # na versão da Microsoft Store os formatos já vêm declarados no pacote;
            # o Windows não deixa o programa mexer no registro, então abrimos a tela de padrões
            QMessageBox.information(self, nome_app(), T(
                "Na versão da Microsoft Store, os arquivos .stl, .3mf, .obj e .ply já aparecem no “Abrir com”.\n\n"
                "Para usar o {app} como padrão, na tela que vai abrir procure “{app}” e escolha-o para cada formato.",
                app=nome_app()))
            try:
                os.startfile("ms-settings:defaultapps")
            except Exception:
                pass
            return
        if not getattr(sys, "frozen", False):
            QMessageBox.information(self, nome_app(), T("Esta opção só funciona na versão .exe do programa."))
            return
        import winreg
        exe = sys.executable
        nome_exe = os.path.basename(exe)
        progid = "MeshDeck.modelo"
        raiz = winreg.HKEY_CURRENT_USER
        try:
            def gravar(chave, valor, nome=""):
                with winreg.CreateKey(raiz, chave) as k:
                    winreg.SetValueEx(k, nome, 0, winreg.REG_SZ, valor)
            gravar(rf"Software\Classes\{progid}", T("Modelos 3D"))
            gravar(rf"Software\Classes\{progid}\DefaultIcon", f'"{exe}",0')
            gravar(rf"Software\Classes\{progid}\shell\open\command", f'"{exe}" "%1"')
            gravar(rf"Software\Classes\Applications\{nome_exe}", nome_app(), "FriendlyAppName")
            gravar(rf"Software\Classes\Applications\{nome_exe}\shell\open\command", f'"{exe}" "%1"')
            for ext in FORMATOS:
                with winreg.CreateKey(raiz, rf"Software\Classes\{ext}\OpenWithProgids") as k:
                    winreg.SetValueEx(k, progid, 0, winreg.REG_NONE, b"")
                gravar(rf"Software\Classes\Applications\{nome_exe}\SupportedTypes", "", ext)
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
        except Exception as ex:
            QMessageBox.critical(self, nome_app(), T("Não foi possível registrar no Windows:") + f"\n{ex}")
            return
        QMessageBox.information(self, nome_app(), T(
            "Pronto! O programa foi registrado no Windows.\n\nNa janela “Abrir com” que vai aparecer, escolha "
            "“{app}” e clique em “Sempre”.\n\nPara os outros formatos (.3mf, .obj, .ply): clique com o botão direito "
            "no arquivo → Abrir com → Escolher outro aplicativo → {app} → Sempre.\n\nSe mudar o programa de pasta, "
            "use esta opção novamente.", app=nome_app()))
        m = self.sel
        alvo = m.caminho if (m is not None and m.caminho.lower().endswith(FORMATOS) and os.path.isfile(m.caminho)) else None
        if alvo:
            try:
                subprocess.Popen(["rundll32.exe", "shell32.dll,OpenAs_RunDLL", alvo])
            except Exception:
                pass

    # ---- menu do botão direito ----
    def _menu_contexto(self, pos):
        menu = QMenu(self)
        tem, sel = bool(self.cena.pecas), self.sel is not None
        if not tem:
            menu.addAction(T("Abrir…") + "\tCtrl+O", self.abrir_dialogo)
            menu.addAction(T("Adicionar à mesa") + "…\tCtrl+I", self.importar_dialogo)
            menu.exec(pos)
            return

        for chave, texto, tecla in (("mover", T("Mover"), "M"), ("girar", T("Rotacionar"), "R"),
                                    ("escala", T("Escalar"), "S"), ("medir", T("Medir distância"), "D"),
                                    ("face", T("Face na mesa"), "L")):
            a = menu.addAction(f"{texto}\t{tecla}")
            a.setCheckable(True)
            a.setChecked(self.visor.ferramenta == chave)
            a.setEnabled(sel or chave in ("medir", "face"))
            a.triggered.connect(lambda _=False, k=chave: self._alternar_ferramenta(k))
        menu.addSeparator()

        sub = menu.addMenu(T("Rotação 90°"))
        sub.setEnabled(sel)
        for i, eixo in enumerate("XYZ"):
            for graus in (-90, 90):
                sub.addAction(f"{eixo}   {'−' if graus < 0 else '+'}90°",
                              lambda e=i, g=graus: self._girar(e, g))
        a = menu.addAction(T("Centralizar na mesa"), self._centralizar)
        a.setEnabled(sel)
        menu.addAction(T("Organizar automaticamente"), self.organizar)
        menu.addSeparator()
        a = menu.addAction(icone_mesa("separar"), T("Separar em partes") + "\tCtrl+Shift+S", self.separar_objeto)
        a.setEnabled(sel)
        n_grupo = len(self.cena.grupo())
        a = menu.addAction(icone_mesa("juntar"), T("Juntar peças selecionadas ({n})", n=n_grupo) + "\tCtrl+J",
                           self.juntar_objetos)
        a.setEnabled(n_grupo > 1)
        menu.addAction(T("Selecionar todas") + "\tCtrl+A", self.selecionar_tudo)
        a = menu.addAction(T("Remover objeto") + "\tDel", self.remover_objeto)
        a.setEnabled(sel)
        menu.addSeparator()

        a = menu.addAction(T("Desfazer") + "\tCtrl+Z", self.desfazer)
        a.setEnabled(bool(self.cena._desfazer))
        a = menu.addAction(T("Refazer") + "\tCtrl+Y", self.refazer)
        a.setEnabled(bool(self.cena._refazer))
        menu.addSeparator()

        menu.addAction(icone_mesa("exibir"), T("Tirar print da mesa (PNG)…"), self.salvar_captura)
        if sys.platform == "win32":
            menu.addSeparator()
            menu.addAction(T("Abrir no fatiador ({f})", f=ler_fatiador()[0]), self.abrir_mesa_no_fatiador)
        if EXTRAS_MENU_MESA:
            menu.addSeparator()
            _aplicar_extras(EXTRAS_MENU_MESA, self, menu)
        menu.exec(pos)

    def abrir_mesa_no_fatiador(self):
        """Manda as peças da mesa, já posicionadas, para o fatiador (num .3mf temporário)."""
        pecas = list(self.cena.pecas)
        if not pecas:
            return
        import tempfile
        mesa = self.visor.mesa  # os fatiadores contam a mesa a partir do canto, então desloca os objetos
        desloc = np.array([mesa[0] / 2, mesa[1] / 2, 0.0], dtype=np.float32)
        base = os.path.splitext(pecas[0].nome)[0] if len(pecas) == 1 else "mesa"
        base = re.sub(r"[^\w\-]+", "_", base).strip("_") or "modelo"
        pasta = os.path.join(tempfile.gettempdir(), "MeshDeck", "fatiador")
        os.makedirs(pasta, exist_ok=True)
        destino = os.path.join(pasta, f"{base}_{time.strftime('%H%M%S')}.3mf")
        try:
            salvar_3mf(destino, [(m.nome, m.atual + desloc) for m in pecas])
        except Exception as ex:
            QMessageBox.warning(self, nome_app(), T("Não foi possível preparar o arquivo: {e}", e=ex))
            return
        if abrir_no_fatiador(self, [destino]):
            self.statusBar().showMessage(T("Abrindo no {f}…", f=ler_fatiador()[0]), 6000)

    # ---- configurações salvas ----
    def _carregar_cfg(self):
        c = self.cfg
        self.visor.cor = QColor(str(c.value("cor", "#4fc3f7")))
        self.visor.modo = int(c.value("modo", 0, type=int))
        self.visor.mostrar_mesa = bool(c.value("mostrar_mesa", True, type=bool))
        self.visor.mesa = [float(c.value("mesa_x", MESA_PADRAO[0], type=float)),
                           float(c.value("mesa_y", MESA_PADRAO[1], type=float)),
                           float(c.value("mesa_z", MESA_PADRAO[2], type=float))]
        geo = c.value("geometria")
        if geo is not None:
            self.restoreGeometry(geo)

        for w in [self.cmb_modo, self.cb_mesa, self.ed_nome_mesa] + self.sb_mesa:
            w.blockSignals(True)
        self.ed_nome_mesa.setText(str(c.value("mesa_nome", "") or ""))
        self.cmb_modo.setCurrentIndex(self.visor.modo)
        self.cb_mesa.setChecked(self.visor.mostrar_mesa)
        for i, sb in enumerate(self.sb_mesa):
            sb.setValue(self.visor.mesa[i])
        for w in [self.cmb_modo, self.cb_mesa, self.ed_nome_mesa] + self.sb_mesa:
            w.blockSignals(False)
        self._pintar_botao_cor()
        self.visor.mostrar_medidor(self.cb_medidor.isChecked())
        self.visor.enquadrar()

    def closeEvent(self, e):
        self.cfg.setValue("geometria", self.saveGeometry())
        self.biblioteca.salvar_estado()
        guardar_copia_cfg(self.cfg)
        self.miniaturas.parar()
        super().closeEvent(e)

    # ---- abrir / importar ----
    def abrir_dialogo(self):
        pasta = str(self.cfg.value("ultima_pasta", os.path.expanduser("~")))
        caminhos, _ = QFileDialog.getOpenFileNames(self, T("Abrir"), pasta, filtro_arquivos())
        if caminhos:
            self.abrir(caminhos, substituir=True)

    def importar_dialogo(self):
        pasta = str(self.cfg.value("ultima_pasta", os.path.expanduser("~")))
        caminhos, _ = QFileDialog.getOpenFileNames(self, T("Importar para a mesa"), pasta, filtro_arquivos())
        if caminhos:
            self.abrir(caminhos, substituir=False)

    def _escolher_do_zip(self, caminho):
        membros = modelos_no_zip(caminho)
        if not membros:
            QMessageBox.information(self, nome_app(), T("Nenhum modelo 3D encontrado em:\n{c}", c=caminho))
            return []
        if len(membros) == 1:
            return membros
        dlg = QDialog(self)
        dlg.setWindowTitle(T("{arq} — selecionar modelos", arq=os.path.basename(caminho)))
        dlg.resize(480, 440)
        v = QVBoxLayout(dlg)
        v.addWidget(QLabel(T("Modelos neste arquivo: {n}. Selecione os que deseja abrir:", n=len(membros))))
        lista = QListWidget()
        for m in membros:
            it = QListWidgetItem(m)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked)
            lista.addItem(it)
        v.addWidget(lista, 1)
        linha = QHBoxLayout()
        for texto, estado in ((T("Selecionar todos"), Qt.CheckState.Checked), (T("Limpar seleção"), Qt.CheckState.Unchecked)):
            b = QPushButton(texto)
            b.clicked.connect(lambda _=False, e=estado: [lista.item(i).setCheckState(e) for i in range(lista.count())])
            linha.addWidget(b)
        linha.addStretch(1)
        v.addLayout(linha)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText(T("Abrir"))
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText(T("Cancelar"))
        botoes.accepted.connect(dlg.accept)
        botoes.rejected.connect(dlg.reject)
        v.addWidget(botoes)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return []
        return [lista.item(i).text() for i in range(lista.count())
                if lista.item(i).checkState() == Qt.CheckState.Checked]

    def _carregar(self, caminhos):
        """Lê os arquivos fora da janela (ela continua viva, com barra de progresso e Cancelar)."""
        if self._ocupado:
            return []
        fila = []                                   # (caminho, itens do zip ou None)
        for c in caminhos:
            if c.lower().endswith(".zip"):
                try:
                    membros = self._escolher_do_zip(c)
                except Exception as ex:
                    QMessageBox.warning(self, nome_app(), T("Não foi possível abrir:") + f"\n\n{os.path.basename(c)}: {ex}")
                    continue
                if membros:
                    fila.append((c, membros))
            else:
                fila.append((c, None))
        if not fila:
            return []
        modelos, erros, andamento = [], [], [0]
        cancelar = threading.Event()

        def ler():
            for i, (c, membros) in enumerate(fila):
                andamento[0] = i
                if cancelar.is_set():
                    return
                try:
                    if c.lower().endswith(EXT_MESA):
                        novos = ler_mesa(c)
                        for m in novos:
                            m.da_mesa = True
                    elif membros is None:
                        tris, nomes, rot = carregar_modelo_partes(c)
                        novos = [Modelo(tris, c, None, nomes, rot)]
                    else:
                        novos = []
                        chave = hashlib.sha1(c.encode("utf-8", "ignore")).hexdigest()[:10]
                        for membro, alvo in extrair_do_zip(c, membros, pasta_temporaria(os.path.join("zip", chave))):
                            if cancelar.is_set():
                                return
                            try:
                                tris, nomes, rot = carregar_modelo_partes(alvo)
                                novos.append(Modelo(tris, c, os.path.basename(membro), nomes, rot))
                            except Exception as ex:
                                erros.append(f"{os.path.basename(c)} › {membro}: {ex}")
                    for m in novos:
                        m.preparar()
                    modelos.extend(novos)
                except MemoryError:
                    erros.append(f"{os.path.basename(c)}: " + T("faltou memória para abrir este modelo"))
                except Exception as ex:
                    erros.append(f"{os.path.basename(c)}: {ex}")

        self._ocupado = True
        volta = QEventLoop()
        self._leitura.fazer(ler, lambda _r, erro: (erro and erros.append(str(erro)), volta.quit()))
        aviso = self._carregando
        inicio = time.monotonic()

        def atualizar():
            if time.monotonic() - inicio < 0.18 or cancelar.is_set():
                return
            i = andamento[0]
            c = fila[min(i, len(fila) - 1)][0]
            try:
                mb = f"{num(os.path.getsize(c) / (1024 * 1024), 1)} MB"
            except OSError:
                mb = ""
            aviso.mostrar(os.path.basename(c), (T("{a} de {b}", a=i + 1, b=len(fila)) + "   ·   " if len(fila) > 1 else "") + mb,
                          i, len(fila))
            if not aviso.isVisible():
                aviso.show()
                aviso.raise_()

        def parar():
            cancelar.set()
            volta.quit()
        relogio = QTimer()
        relogio.timeout.connect(atualizar)
        relogio.start(60)
        aviso.b.clicked.connect(parar)
        try:
            volta.exec()
        finally:
            relogio.stop()
            aviso.b.clicked.disconnect(parar)
            aviso.hide()
            self._ocupado = False
        if cancelar.is_set():
            return []
        if erros:
            QMessageBox.warning(self, nome_app(), T("Não foi possível abrir:") + "\n\n" + "\n".join(erros[:12]))
        return modelos

    def abrir(self, caminhos, substituir=True, trocar_pagina=True):
        if isinstance(caminhos, str):
            caminhos = [caminhos]
        modelos = self._carregar(caminhos)
        if not modelos:
            return
        self.cena.registrar()
        if substituir:
            self.cena.pecas = []
            self.cena.selecionada = None
            self._arquivo_mesa = None
        for m in modelos:
            if getattr(m, "da_mesa", False):        # veio de uma mesa salva: fica onde estava
                self.cena.pecas.append(m)
                self.cena.selecionada, self.cena.extras = m, []
            else:
                self.cena.adicionar(m)
        if substituir and len(modelos) > 1 and not any(getattr(m, "da_mesa", False) for m in modelos):
            self.cena.organizar(self.visor.mesa[0])
        if substituir and len(caminhos) == 1 and caminhos[0].lower().endswith(EXT_MESA):
            self._arquivo_mesa = caminhos[0]
        self.cfg.setValue("ultima_pasta", os.path.dirname(caminhos[0]))
        self.biblioteca.anotar_recentes(caminhos)
        self.visor.aviso_partes.hide()
        QTimer.singleShot(80, lambda ms=list(modelos): self._avisar_partes(ms))   # depois de desenhar a mesa
        if trocar_pagina:
            self._ir_para(self.PAG_VISUALIZADOR)
        self.visor.atualizar(enquadrar=True)
        self._atualizar_painel()

    def dragEnterEvent(self, e):
        if isinstance(e.source(), GradeArquivos):   # arrasto de dentro da biblioteca: só vale soltar numa janela dela
            e.ignore()
            return
        if any(u.toLocalFile().lower().endswith(EXTENSOES_ABRIR) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        caminhos = [u.toLocalFile() for u in e.mimeData().urls()
                    if u.toLocalFile().lower().endswith(EXTENSOES_ABRIR)]
        if caminhos:
            # mesa vazia: abre; já tem objeto: importa junto
            self.abrir(caminhos, substituir=not self.cena.pecas)

    # ---- salvar a mesa ----
    def salvar_mesa(self, como=False):
        if not self.cena.pecas or self._ocupado:
            return
        caminho = None if como else self._arquivo_mesa
        if caminho is None:
            nome = os.path.splitext(self.cena.pecas[0].nome)[0] if len(self.cena.pecas) == 1 else T("Minha mesa")
            pasta = os.path.dirname(self._arquivo_mesa) if self._arquivo_mesa else str(
                self.cfg.value("ultima_pasta", os.path.expanduser("~")))
            nome = re.sub(r'[<>:"/\\|?*]+', "_", nome)
            caminho, _ = QFileDialog.getSaveFileName(self, T("Salvar mesa"), os.path.join(pasta, nome + EXT_MESA),
                                                     f"{T('Mesa do MeshDeck')} (*{EXT_MESA})")
            if not caminho:
                return
            if not caminho.lower().endswith(EXT_MESA):
                caminho += EXT_MESA
        # fotografia da mesa: dá para continuar mexendo enquanto grava
        pecas = [copy.copy(m) for m in self.cena.pecas]
        self.statusBar().showMessage(T("Salvando a mesa…"))

        def pronto(_r, erro):
            if erro is not None:
                self.statusBar().clearMessage()
                QMessageBox.critical(self, nome_app(), T("Não foi possível salvar a mesa:") + f"\n{erro}")
                return
            self._arquivo_mesa = caminho
            self.biblioteca.anotar_recentes([caminho])
            self.statusBar().showMessage(T("Mesa salva: {c}", c=caminho), 6000)
        self._leitura.fazer(lambda: salvar_mesa(caminho, pecas), pronto)

    def _icone_da_peca(self, caminho):
        pm = self.miniaturas.pixmap(caminho)
        for i, m in enumerate(self.cena.pecas):
            if m.caminho == caminho and pm is not None and i < self.lista_objetos.count():
                self.lista_objetos.item(i).setIcon(QIcon(pm))

    # ---- exportar ----
    def _sufixo(self, m):
        if m.uniforme and abs(m.S[0] - 1) > 1e-6:
            return f"_{num(m.S[0] * 100, 0)}pct"
        return "_editado"

    def exportar(self, fmt="stl"):
        pecas = self.cena.pecas
        if not pecas:
            return
        fmt = fmt if fmt in FORMATOS_EXPORTAR else "stl"
        sigla = fmt.upper()
        titulo = T("Exportar {f}", f=sigla)
        lista = pecas
        if len(pecas) > 1:
            caixa = QMessageBox(self)
            caixa.setWindowTitle(titulo)
            caixa.setText(T("Objetos na mesa: {n}. O que deseja exportar?", n=len(pecas)))
            b_todos = caixa.addButton(T("Todos em um arquivo"), QMessageBox.ButtonRole.AcceptRole)
            b_cada = caixa.addButton(T("Cada peça num arquivo"), QMessageBox.ButtonRole.AcceptRole)
            grupo = self.cena.grupo()
            b_sel = caixa.addButton(T("Somente as selecionadas ({n})", n=len(grupo)) if len(grupo) > 1
                                    else T("Somente o selecionado"), QMessageBox.ButtonRole.AcceptRole)
            caixa.addButton(T("Cancelar"), QMessageBox.ButtonRole.RejectRole)
            caixa.exec()
            if caixa.clickedButton() is b_todos:
                lista = pecas
            elif caixa.clickedButton() is b_cada:
                self._exportar_separadas(fmt, pecas)
                return
            elif caixa.clickedButton() is b_sel and grupo:
                lista = grupo
            else:
                return
        primeira = lista[0]
        pasta = os.path.dirname(primeira.caminho)
        ext = "." + fmt
        if len(lista) == 1:
            sugestao = os.path.splitext(primeira.nome)[0] + self._sufixo(primeira) + ext
        else:
            sugestao = "mesa_" + time.strftime("%Y%m%d_%H%M") + ext
        caminho, _ = QFileDialog.getSaveFileName(self, titulo, os.path.join(pasta, sugestao),
                                                 T("Arquivos {f}", f=sigla) + f" (*{ext})")
        if not caminho:
            return
        if not caminho.lower().endswith(ext):
            caminho += ext
        try:
            if fmt == "stl":
                salvar_stl(caminho, np.concatenate([m.atual for m in lista]),
                           f"{APP_NOME} - {os.path.splitext(os.path.basename(caminho))[0]}")
            elif fmt == "3mf":
                # os fatiadores contam a mesa a partir do canto: desloca para cair no mesmo lugar
                mesa = self.visor.mesa
                desloc = np.array([mesa[0] / 2, mesa[1] / 2, 0.0], dtype=np.float32)
                salvar_3mf(caminho, [(m.nome, m.atual + desloc) for m in lista])
            elif fmt == "obj":
                salvar_obj(caminho, [(m.nome, m.atual) for m in lista])
            else:
                salvar_ply(caminho, np.concatenate([m.atual for m in lista]))
        except Exception as ex:
            QMessageBox.critical(self, nome_app(), T("Não foi possível exportar:") + f"\n{ex}")
            return
        self.statusBar().showMessage(T("Exportado: {c}", c=caminho), 8000)

    def _exportar_separadas(self, fmt, pecas):
        """Cada peça da mesa vira um arquivo próprio, na pasta escolhida."""
        pasta = QFileDialog.getExistingDirectory(self, T("Escolha a pasta para salvar as peças"),
                                                 os.path.dirname(pecas[0].caminho))
        if not pasta:
            return
        ext = "." + fmt
        salvos, erros = 0, []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for m in pecas:
                base = re.sub(r'[<>:"/\\|?*]+', "_", os.path.splitext(m.nome)[0]).strip(" .") or "peca"
                caminho = nome_livre(pasta, base + ext)
                try:
                    if fmt == "stl":
                        salvar_stl(caminho, m.atual, f"{APP_NOME} - {base}")
                    elif fmt == "3mf":
                        mesa = self.visor.mesa
                        desloc = np.array([mesa[0] / 2, mesa[1] / 2, 0.0], dtype=np.float32)
                        salvar_3mf(caminho, [(m.nome, m.atual + desloc)])
                    elif fmt == "obj":
                        salvar_obj(caminho, [(m.nome, m.atual)])
                    else:
                        salvar_ply(caminho, m.atual)
                    salvos += 1
                except Exception as ex:
                    erros.append(f"{m.nome}: {ex}")
        finally:
            QApplication.restoreOverrideCursor()
        if erros:
            QMessageBox.warning(self, nome_app(), T("Não foi possível exportar:") + "\n\n" + "\n".join(erros[:12]))
        self.statusBar().showMessage(T("{n} arquivos salvos em {p}", n=salvos, p=pasta), 8000)

    def salvar_captura(self):
        if not self.cena.pecas:
            return
        img = self.visor.capturar()
        base = os.path.splitext(self.cena.pecas[0].nome)[0] if len(self.cena.pecas) == 1 else "mesa"
        pasta = str(self.cfg.value("pasta_imagens", self.cfg.value("ultima_pasta", os.path.expanduser("~"))))
        caminho, _ = QFileDialog.getSaveFileName(self, T("Salvar captura de tela"), os.path.join(pasta, base + ".png"),
                                                 f"{T('Imagem PNG')} (*.png)")
        if not caminho:
            return
        if not caminho.lower().endswith(".png"):
            caminho += ".png"
        if img.save(caminho, "PNG"):
            self.cfg.setValue("pasta_imagens", os.path.dirname(caminho))
            self.statusBar().showMessage(T("Captura salva: {c}", c=caminho), 8000)
        else:
            QMessageBox.critical(self, nome_app(), T("Não foi possível salvar a captura de tela."))

    # ---- edição ----
    @property
    def sel(self):
        return self.cena.selecionada

    def _refazer_tela(self, enquadrar=False):
        self.visor.atualizar(enquadrar=enquadrar)
        self._atualizar_painel()

    def desfazer(self):
        if self.paginas.currentIndex() == self.PAG_BIBLIOTECA:
            self.biblioteca.desfazer()
            return
        if self._no_visualizador() and self.visor._arr is None and self.cena.desfazer():
            self._refazer_tela()
            self.statusBar().showMessage(T("Ação desfeita"), 2000)

    def refazer(self):
        if self._no_visualizador() and self.visor._arr is None and self.cena.refazer():
            self._refazer_tela()
            self.statusBar().showMessage(T("Ação refeita"), 2000)

    def remover_objeto(self):
        if self.paginas.currentIndex() == self.PAG_BIBLIOTECA:
            self.biblioteca.excluir()
            return
        if not self._no_visualizador() or self.sel is None:
            return
        self.cena.registrar()
        for m in self.cena.grupo():
            self.cena.remover(m)
        self._refazer_tela()

    def organizar(self):
        if not self.cena.pecas:
            return
        self.cena.registrar()
        self.cena.organizar(self.visor.mesa[0])
        self._refazer_tela(enquadrar=True)

    def _mudou_selecao(self, linha):
        if 0 <= linha < len(self.cena.pecas):
            self.cena.selecionar(self.cena.pecas[linha])
            self.visor.atualizar(manter_medidas=True)
            self._atualizar_campos()

    def _lista_selecao(self):
        pecas = self.cena.pecas
        linhas = sorted({self.lista_objetos.row(it) for it in self.lista_objetos.selectedItems()})
        linhas = [i for i in linhas if 0 <= i < len(pecas)]
        if not linhas:
            return
        atual = self.lista_objetos.currentRow()
        principal = atual if atual in linhas else linhas[0]
        self.cena.selecionada = pecas[principal]
        self.cena.extras = [pecas[i] for i in linhas if i != principal]
        self.visor.atualizar(manter_medidas=True)
        self._atualizar_barra_mesa()
        self.b_juntar.setEnabled(len(linhas) > 1)
        self._atualizar_campos()

    # ---- separar, juntar e face na mesa ----
    def selecionar_tudo(self):
        if not self._no_visualizador() or not self.cena.pecas:
            return
        if self.sel is None:
            self.cena.selecionada = self.cena.pecas[0]
        self.cena.extras = [m for m in self.cena.pecas if m is not self.sel]
        self.visor.update()
        self._atualizar_painel()

    def _avisar_partes(self, modelos):
        """Mostra 'Este modelo tem N partes · Separar' quando o arquivo aberto tem partes soltas."""
        self.visor.aviso_partes.hide()
        self._modelo_aviso = None
        candidatos = [m for m in modelos if len(m.original) <= 1_500_000 and not getattr(m, "da_mesa", False)]

        def contar():
            for m in candidatos:
                if any(m is q for q in self.cena.pecas) and len(m.partes()) > 1:
                    return m
            return None

        def chegou(m, _erro):
            if m is not None and any(m is q for q in self.cena.pecas):
                self._modelo_aviso = m
                self.visor.mostrar_aviso_partes(T("“{nome}” tem {n} partes soltas", nome=m.nome, n=len(m.partes())))
        if candidatos:
            self._contas.fazer(contar, chegou)

    def _suavizar_novas(self):
        """Peças que acabaram de chegar: calcula a superfície lisa em segundo plano."""
        for m in self.cena.pecas:
            if m.suaves is None and not getattr(m, "_na_fila", False) and len(m.base) <= SUAVIZAR_ATE:
                m._na_fila = True
                self._contas.fazer(m.suavizar, lambda sim, _e: sim and self.visor.update())

    def _separar_do_aviso(self):
        m = getattr(self, "_modelo_aviso", None)
        self.visor.aviso_partes.hide()
        if m is not None and any(m is q for q in self.cena.pecas):
            self.separar_objeto(m)

    def separar_objeto(self, m=None):
        if not self._no_visualizador():
            return
        m = m or self.sel
        if m is None:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            partes = m.partes()
        finally:
            QApplication.restoreOverrideCursor()
        if len(partes) < 2:
            self.statusBar().showMessage(T("Esta peça é uma parte só: não há o que separar."), 5000)
            return
        if len(partes) > LIMITE_PARTES:
            r = QMessageBox.question(self, nome_app(), T(
                "Este modelo tem {n} partes soltas. Separar todas pode deixar o programa lento. Separar mesmo assim?",
                n=len(partes)))
            if r != QMessageBox.StandardButton.Yes:
                return
        base = os.path.splitext(m.nome)[0]
        novos = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for i, (nome, idx) in enumerate(partes, 1):
                t = np.ascontiguousarray(m.atual[idx])
                pts = t.reshape(-1, 3)
                centro = (pts.min(0) + pts.max(0)) / 2
                q = Modelo(t, m.caminho, nome or T("{nome} · parte {n}", nome=base, n=i))
                q.definir(pos=np.array(centro[:2], dtype=np.float64))
                q.oculto = m.oculto
                novos.append(q)
        finally:
            QApplication.restoreOverrideCursor()
        self.cena.registrar()
        i = next(k for k, q in enumerate(self.cena.pecas) if q is m)
        self.cena.pecas[i:i + 1] = novos
        self.cena.selecionada, self.cena.extras = novos[0], []
        if getattr(self, "_modelo_aviso", None) is m:
            self.visor.aviso_partes.hide()
        self._refazer_tela()
        self.statusBar().showMessage(T("Separado em {n} peças. Clique numa delas para mover sozinha.", n=len(novos)), 6000)

    def juntar_objetos(self):
        if not self._no_visualizador():
            return
        grupo = self.cena.grupo()
        if len(grupo) < 2:
            self.statusBar().showMessage(T("Selecione duas ou mais peças com Ctrl + clique para juntar."), 5000)
            return
        tris = np.ascontiguousarray(np.concatenate([q.atual for q in grupo]))
        pts = tris.reshape(-1, 3)
        centro = (pts.min(0) + pts.max(0)) / 2
        novo = Modelo(tris, grupo[0].caminho, T("Peças juntas ({n})", n=len(grupo)))
        novo.definir(pos=np.array(centro[:2], dtype=np.float64))
        self.cena.registrar()
        primeira = min(k for k, q in enumerate(self.cena.pecas) if any(q is g for g in grupo))
        resto = [q for q in self.cena.pecas if not any(q is g for g in grupo)]
        resto.insert(min(primeira, len(resto)), novo)
        self.cena.pecas = resto
        self.cena.selecionada, self.cena.extras = novo, []
        self._refazer_tela()

    def _deitar_face(self, peca, normal):
        self.cena.registrar()
        self.cena.selecionar(peca)
        peca.definir(R=rotacao_entre(normal, [0.0, 0.0, -1.0]) @ peca.R)
        self.visor.definir_ferramenta(None)
        self._refazer_tela()

    def _mudou_posicao(self, i, valor):
        m = self.sel
        if m is None:
            return
        centro = (m.mn + m.mx) / 2
        alvo = valor - self.visor.mesa[i] / 2
        pos = m.pos.copy()
        pos[i] += alvo - centro[i]
        self.cena.registrar()
        m.definir(pos=pos)
        self._refazer_tela()

    def _centralizar(self):
        if self.sel is None:
            return
        self.cena.registrar()
        self.sel.definir(pos=np.zeros(2))
        self._refazer_tela()

    def _mudou_medida(self, i, valor):
        m = self.sel
        if m is None or m.dim[i] <= 1e-9:
            return
        fator = valor / m.dim[i]
        S = m.S.copy()
        if self.cb_prop.isChecked():
            S *= fator
        else:
            S[m.eixo_local(i)] *= fator
        self.cena.registrar()
        m.definir(S=S)
        self._refazer_tela()

    def _mudou_pct(self, valor):
        if self.sel is None:
            return
        self.cena.registrar()
        self.sel.definir(S=np.full(3, valor / 100.0))
        self._refazer_tela()

    def _mudou_proporcao(self, sim):
        self.visor.manter_proporcao = sim

    def _girar(self, eixo, graus):
        if self.sel is None:
            return
        self.cena.registrar()
        self.sel.girar(eixo, graus)
        self._refazer_tela()

    def redefinir(self):
        if self.sel is None:
            return
        self.cena.registrar()
        pos = self.sel.pos.copy()
        self.sel.restaurar()
        self.sel.definir(pos=pos)
        self._refazer_tela()

    # ---- exibição ----
    def _mudou_modo(self, i):
        self.visor.modo = i
        self.cfg.setValue("modo", i)
        self.visor.update()

    def _mudou_mostrar_mesa(self, sim):
        self.visor.mostrar_mesa = sim
        self.cfg.setValue("mostrar_mesa", sim)
        self.visor.update()
        self._atualizar_campos()

    def _escolher_cor(self):
        cor = QColorDialog.getColor(self.visor.cor, self, T("Cor do objeto"))
        if cor.isValid():
            self.visor.cor = cor
            self._cor_rapida(cor.name())

    def _pintar_botao_cor(self):
        c = self.visor.cor
        texto = "#000" if c.lightness() > 140 else "#fff"
        self.b_cor.setText(c.name().upper())
        self.b_cor.setStyleSheet(f"background:{c.name()}; color:{texto}; border:1px solid #555;")

    def _mudou_mesa(self, i, valor):
        self.visor.mesa[i] = valor
        self.cfg.setValue(("mesa_x", "mesa_y", "mesa_z")[i], valor)
        self.visor.update()
        self._atualizar_ocupacao()
        self._atualizar_campos()

    # ---- atualizar campos ----
    def _mostrar_medidas(self, dim):
        for i, sb in enumerate(self.sb_dim):
            sb.blockSignals(True)
            sb.setValue(float(dim[i]))
            sb.blockSignals(False)

    # ---- barra de ferramentas em cima da mesa ----
    def _montar_barra_mesa(self):
        barra = QFrame(self.visor)
        barra.setObjectName("barra3d")
        lay = QHBoxLayout(barra)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        self._botoes_mesa = {}

        def botao(chave, icone, dica, funcao=None, checavel=False):
            b = QToolButton()
            b.setObjectName("icone_mesa")
            b.setIcon(icone_mesa(icone))
            b.setIconSize(QSize(20, 20))
            b.setToolTip(dica)
            b.setCheckable(checavel)
            if funcao:
                b.clicked.connect(lambda _=False: funcao())
            lay.addWidget(b)
            self._botoes_mesa[chave] = b
            return b

        def separador():
            f = QFrame()
            f.setObjectName("separador_mesa")
            f.setFixedSize(1, 22)
            lay.addWidget(f)

        for chave, texto, tecla in (("mover", "Mover", "M"), ("girar", "Rotacionar", "R"),
                                    ("escala", "Escalar", "S"), ("medir", "Medir distância", "D"),
                                    ("face", "Face na mesa", "L")):
            botao(chave, chave, f"{T(texto)}  ({tecla})", lambda k=chave: self._alternar_ferramenta(k), True)
        separador()
        b = botao("90", "90", T("Rotação 90°"))
        menu = QMenu(b)
        for i, eixo in enumerate("XYZ"):
            for graus in (-90, 90):
                menu.addAction(f"{eixo}   {'−' if graus < 0 else '+'}90°", lambda e=i, g=graus: self._girar(e, g))
        b.setMenu(menu)
        b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        botao("centro", "centro", T("Centralizar na mesa"), self._centralizar)
        separador()
        botao("separar", "separar", f"{T('Separar em partes')}  (Ctrl+Shift+S)", self.separar_objeto)
        botao("juntar", "juntar", f"{T('Juntar peças selecionadas')}  (Ctrl+J)", self.juntar_objetos)
        separador()
        botao("organizar", "organizar", T("Organizar automaticamente"), self.organizar)
        botao("desfazer", "desfazer", f"{T('Desfazer')}  (Ctrl+Z)", self.desfazer)
        botao("refazer", "refazer", f"{T('Refazer')}  (Ctrl+Y)", self.refazer)
        barra.adjustSize()
        barra.move(12, 12)
        self.barra_mesa = barra
        self.visor.y_pilula = 12 + barra.sizeHint().height() + 8
        self.visor.fim_ferramentas = 12 + barra.sizeHint().width()
        self._atualizar_barra_mesa()

    def _atualizar_barra_mesa(self):
        if not hasattr(self, "_botoes_mesa"):
            return
        b = self._botoes_mesa
        tem, sel = bool(self.cena.pecas), self.sel is not None
        self.barra_mesa.setVisible(tem)
        for k in ("mover", "girar", "escala", "medir", "face"):
            b[k].setEnabled(sel if k not in ("medir", "face") else tem)
            b[k].setChecked(self.visor.ferramenta == k)
        b["separar"].setEnabled(sel)
        b["juntar"].setEnabled(len(self.cena.grupo()) > 1)
        b["90"].setEnabled(sel)
        b["centro"].setEnabled(sel)
        b["organizar"].setEnabled(tem)
        b["desfazer"].setEnabled(bool(self.cena._desfazer))
        b["refazer"].setEnabled(bool(self.cena._refazer))

    def _atualizar_painel(self):
        self._atualizar_barra_mesa()
        self._suavizar_novas()
        self.lista_objetos.blockSignals(True)
        self.lista_objetos.clear()
        for i, m in enumerate(self.cena.pecas):
            it = QListWidgetItem(m.nome)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Unchecked if getattr(m, "oculto", False) else Qt.CheckState.Checked)
            if self.miniaturas.pedir(m.caminho, 999) and self.miniaturas.pixmap(m.caminho) is not None:
                it.setIcon(QIcon(self.miniaturas.pixmap(m.caminho)))
            d = m.dim
            it.setToolTip(f"{m.caminho}\n{num(d[0])} × {num(d[1])} × {num(d[2])} mm")
            self.lista_objetos.addItem(it)
        grupo = self.cena.grupo()
        for i, m in enumerate(self.cena.pecas):
            if m is self.sel:
                self.lista_objetos.setCurrentRow(i)
        for i, m in enumerate(self.cena.pecas):
            if any(m is q for q in grupo):
                self.lista_objetos.item(i).setSelected(True)
        self.lista_objetos.blockSignals(False)
        self.b_juntar.setEnabled(len(grupo) > 1)
        self._atualizar_ocupacao()
        self._atualizar_campos()

    def _atualizar_campos(self):
        pecas, m = self.cena.pecas, self.sel
        for w in self._controles_cena:
            w.setEnabled(bool(pecas))
        for w in self._controles_objeto:
            w.setEnabled(m is not None)
        if not pecas:
            self.setWindowTitle(nome_app())
        elif len(pecas) == 1:
            self.setWindowTitle(f"{pecas[0].nome} — {nome_app()}")
        else:
            self.setWindowTitle(f"{T('Objetos: {n}', n=len(pecas))} — {nome_app()}")
        self._atualizar_cabecalho()
        if m is None:
            self.lb_escala.setText("")
            self.lb_aviso.hide()
            self.lb_info_modelo.setText("")
            return
        pts = m.original.reshape(-1, 3)
        orig = pts.max(0) - pts.min(0)
        self.lb_info_modelo.setText(
            "<table cellspacing='0' cellpadding='3'>"
            f"<tr><td style='color:#8a9097; padding-right:10px'>{T('Arquivo')}</td><td>{m.nome}</td></tr>"
            f"<tr><td style='color:#8a9097; padding-right:10px'>{T('Triângulos')}</td><td>{num(len(m.original), 0)}</td></tr>"
            f"<tr><td style='color:#8a9097; padding-right:10px'>{T('Tamanho original')}</td>"
            f"<td>{num(orig[0])} × {num(orig[1])} × {num(orig[2])} mm</td></tr></table>")
        self._mostrar_medidas(m.dim)
        centro = (m.mn + m.mx) / 2
        for i, sb in enumerate(self.sb_pos):
            sb.blockSignals(True)
            sb.setValue(float(centro[i] + self.visor.mesa[i] / 2))
            sb.blockSignals(False)
        esc = m.escala_mundo() * 100
        self.sb_pct.blockSignals(True)
        self.sb_pct.setValue(float(esc.max()))
        self.sb_pct.blockSignals(False)
        if m.uniforme:
            self.lb_escala.setText(T("Escala uniforme: {p}%", p=num(esc[0])))
        else:
            self.lb_escala.setText(T("Escala:  X {x}%  ·  Y {y}%  ·  Z {z}%", x=num(esc[0]), y=num(esc[1]), z=num(esc[2])))
        fora = self.visor.mostrar_mesa and any(self.visor.fora_da_mesa(p.mn, p.mx) for p in pecas)
        self.lb_aviso.setText(T("⚠ Objeto fora da área de impressão") if len(pecas) == 1
                              else T("⚠ Há objetos fora da área de impressão"))
        self.lb_aviso.setVisible(fora)


# ---------------------------------------------------------------------------
#  Tema (escuro, claro ou o do Windows)
# ---------------------------------------------------------------------------
class Tema:
    """As cores são escritas para o tema escuro; no claro cada uma vira a equivalente clara."""
    claro = False
    _ESPECIAIS = {"#173b37": "#cfeeea", "#1d4a45": "#bce6e0", "#16302d": "#dbf3f0", "#5fe0cf": "#00776a", "#ffffff": "#ffffff", "#26423f": "#b9dcd8",
                  "#06201d": "#ffffff", "#ff7a7a": "#c93434", COR_DESTAQUE: "#00a08e"}
    _GL = {"ceu": ((0.20, 0.22, 0.25), (0.97, 0.98, 0.99)), "chao": ((0.09, 0.10, 0.11), (0.80, 0.83, 0.86)),
           "mesa": ((0.17, 0.18, 0.20), (0.90, 0.92, 0.94)), "linha": ((0.25, 0.26, 0.29), (0.80, 0.82, 0.85)),
           "linha_forte": ((0.36, 0.38, 0.42), (0.64, 0.67, 0.71))}

    @classmethod
    def gl(cls, nome):
        return cls._GL[nome][1 if cls.claro else 0]

    @classmethod
    def cor(cls, c):
        """Uma cor #rrggbb do tema escuro no tema atual."""
        if not cls.claro:
            return c
        c = c.lower()
        if len(c) == 4:
            c = "#" + "".join(x * 2 for x in c[1:])
        if c in cls._ESPECIAIS:
            return cls._ESPECIAIS[c]
        r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
        v = (r + g + b) / 3
        if max(r, g, b) - min(r, g, b) > 0.22:
            return c
        if v < 0.09:
            n = 0.955
        elif v < 0.30:
            n = 1.0 - (v - 0.09) * 0.95      # quanto mais escuro o fundo, mais claro fica
        elif v < 0.45:
            n = 0.64
        else:
            n = max(0.09, 0.98 - v * 0.95)
        t = (r - v, g - v, b - v)
        return "#%02x%02x%02x" % tuple(int(round(255 * min(1.0, max(0.0, n + x * 0.5)))) for x in t)

    @classmethod
    def qss(cls, texto):
        if not cls.claro:
            return texto
        saida = []
        for regra in texto.split("}"):
            no_destaque = "background: " + COR_DESTAQUE in regra or "background: #00c4ae" in regra
            if not no_destaque:
                regra = re.sub(r"color: white\b", "color: rgb(20,24,28)", regra)
            regra = re.sub(r"rgba\((?:20,22,25|31,33,36),(\d+)\)", r"rgba(255,255,255,\1)", regra)
            saida.append(re.sub(r"#[0-9a-fA-F]{6}\b|(?<=: )#[0-9a-fA-F]{3}\b", lambda m: cls.cor(m.group(0)), regra))
        return "}".join(saida)

    @staticmethod
    def do_windows():
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Light

    @classmethod
    def escolher(cls, modo):
        """modo: "sistema", "escuro" ou "claro". Devolve True se mudou."""
        claro = cls.do_windows() if modo == "sistema" else modo == "claro"
        mudou, cls.claro = claro != cls.claro, claro
        return mudou


def _setas():
    """Setinhas dos campos de número e das listas (o estilo só aceita imagem em arquivo)."""
    caminhos = []
    for nome, pontos in (("cima", ((4, 13), (10, 7), (16, 13))), ("baixo", ((4, 7), (10, 13), (16, 7))),
                         ("dir", ((7, 4), (13, 10), (7, 16))), ("fechar", None)):
        pm = QPixmap(20, 20)
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setPen(QPen(QColor(Tema.cor("#b5bac1")), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        if pontos is None:
            q.drawLine(QPointF(5, 5), QPointF(15, 15))
            q.drawLine(QPointF(15, 5), QPointF(5, 15))
        else:
            q.drawPolyline([QPointF(x, y) for x, y in pontos])
        q.end()
        c = os.path.join(pasta_dados("tema"), f"seta_{nome}_{'claro' if Tema.claro else 'escuro'}.png")
        pm.save(c, "PNG")
        caminhos.append('"' + c.replace("\\", "/") + '"')
    pm = QPixmap(28, 28)
    pm.fill(Qt.GlobalColor.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    q.setPen(QPen(QColor("white"), 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    q.drawPolyline([QPointF(7, 14.5), QPointF(12, 19.5), QPointF(21, 9)])
    q.end()
    c = os.path.join(pasta_dados("tema"), "marcado.png")
    pm.save(c, "PNG")
    return caminhos + ['"' + c.replace("\\", "/") + '"']


def aplicar_tema(app):
    app.setStyle("Fusion")
    p = QPalette()
    cores = {
        QPalette.ColorRole.Window: "#1f2124", QPalette.ColorRole.WindowText: "#e6e6e6",
        QPalette.ColorRole.Base: "#15171a", QPalette.ColorRole.AlternateBase: "#24272b",
        QPalette.ColorRole.Text: "#e6e6e6", QPalette.ColorRole.Button: "#2c2f34",
        QPalette.ColorRole.ButtonText: "#e6e6e6", QPalette.ColorRole.Highlight: COR_DESTAQUE,
        QPalette.ColorRole.HighlightedText: "#fefefe", QPalette.ColorRole.ToolTipBase: "#2c2f34",
        QPalette.ColorRole.ToolTipText: "#e6e6e6", QPalette.ColorRole.PlaceholderText: "#777777",
    }
    for papel, cor in cores.items():
        p.setColor(papel, QColor(Tema.cor(cor)))
    p.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(Tema.cor("#666666")))
    p.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(Tema.cor("#666666")))
    app.setPalette(p)
    seta_cima, seta_baixo, seta_dir, fechar, marcado = _setas()
    app.setStyleSheet(Tema.qss(f"""
        QWidget {{ font-size: 13px; }}
        QFrame#topo {{ background: #17191c; border-bottom: 1px solid #33363b; }}
        QFrame#topo QPushButton {{ background: transparent; border: 1px solid #3c4046; border-radius: 8px; padding: 6px 14px; }}
        QFrame#topo QPushButton:checked {{ background: {COR_DESTAQUE}; color: white; border-color: {COR_DESTAQUE}; font-weight: bold; }}
        QWidget#troca_tela QPushButton {{ background: transparent; border: 1px solid #3c4046; border-radius: 8px; padding: 4px 14px; }}
        QWidget#troca_tela QPushButton:hover {{ border-color: {COR_DESTAQUE}; }}
        QWidget#troca_tela QPushButton:checked {{ background: {COR_DESTAQUE}; color: white; border-color: {COR_DESTAQUE}; font-weight: bold; }}
        QLabel#titulo {{ color: {COR_DESTAQUE}; font-weight: bold; font-size: 14px; }}
        QWidget#lateral {{ background: #141618; border-left: 1px solid #24272b; }}
        QFrame#cartao {{ background: #26292d; border: 1px solid #33363b; border-radius: 10px; }}
        QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
        QTabWidget::pane {{ border: none; }}
        QTabBar::tab {{ background: #26292d; color: #b5bac1; padding: 8px 18px; margin-right: 4px;
                        border-top-left-radius: 8px; border-top-right-radius: 8px; }}
        QTabBar::tab:selected {{ background: {COR_DESTAQUE}; color: white; font-weight: bold; }}
        QTabBar::tab:hover:!selected {{ color: white; }}
        QGroupBox {{ border: 1px solid #33363b; border-radius: 10px; margin-top: 14px;
                     padding: 12px 8px 8px 8px; background: #23262a; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {COR_DESTAQUE}; font-weight: bold; }}
        QPushButton {{ background: #2c2f34; border: 1px solid #3c4046; border-radius: 6px; padding: 6px 10px; }}
        QPushButton:hover {{ border-color: {COR_DESTAQUE}; }}
        QPushButton:pressed {{ background: #24272b; }}
        QPushButton:disabled {{ color: #666; border-color: #2c2f34; }}
        QPushButton#principal {{ background: {COR_DESTAQUE}; color: white; border: none; font-weight: bold; }}
        QPushButton#principal:hover {{ background: #00c4ae; }}
        QDoubleSpinBox, QComboBox, QLineEdit {{ background: #15171a; border: 1px solid #3c4046; border-radius: 5px; padding: 4px 6px; }}
        QDoubleSpinBox:focus, QComboBox:focus, QLineEdit:focus {{ border-color: {COR_DESTAQUE}; }}
        QListWidget {{ background: #15171a; border: 1px solid #33363b; border-radius: 8px; padding: 4px; }}
        QListWidget::item {{ border-radius: 6px; padding: 3px; }}
        QListWidget::item:selected {{ background: rgba(0,174,155,110); color: white; }}
        QListWidget::item:hover:!selected {{ background: #24272b; }}
        QLabel#nome {{ font-weight: bold; font-size: 14px; }}
        QLabel#fraco {{ color: #8a8f96; font-size: 12px; }}
        QLabel#bolha {{ background: rgba(20,22,25,225); color: white; border: 1px solid {COR_DESTAQUE};
                        border-radius: 6px; padding: 5px 10px; font-weight: bold; }}
        QFrame#barra3d {{ background: rgba(31,33,36,215); border: 1px solid #3c4046; border-radius: 10px; }}
        QFrame#barra3d QToolButton {{ background: transparent; color: #e6e6e6; border: 1px solid transparent;
                                      border-radius: 7px; padding: 4px 8px; font-size: 12px; }}
        QFrame#barra3d QToolButton:hover {{ border-color: {COR_DESTAQUE}; }}
        QFrame#barra3d QToolButton:disabled {{ color: #5c6066; }}
        QFrame#barra3d QToolButton#icone_mesa {{ padding: 4px; min-width: 28px; min-height: 28px; }}
        QFrame#barra3d QToolButton#icone_mesa::menu-indicator {{ image: none; width: 0; }}
        QFrame#separador_mesa {{ background: #3c4046; border: none; }}
        QFrame#barra3d QToolButton:checked {{ background: {COR_DESTAQUE}; color: white; font-weight: bold; }}
        QMenu {{ background: #26292d; border: 1px solid #3c4046; padding: 4px; }}
        QMenu::item {{ padding: 6px 18px; border-radius: 4px; }}
        QMenu::item:selected {{ background: {COR_DESTAQUE}; color: white; }}
        QLabel#pilula {{ background: {COR_DESTAQUE}; color: white; border-radius: 8px; padding: 6px 12px; font-weight: bold; }}
        QFrame#divisoria {{ background: #33363b; max-height: 1px; min-height: 1px; margin: 4px 0; }}
        QToolButton#navegar {{ background: #2c2f34; border: 1px solid #3c4046; border-radius: 6px;
                               font-size: 15px; font-weight: bold; min-width: 30px; min-height: 26px; }}
        QToolButton#navegar:hover {{ border-color: {COR_DESTAQUE}; }}
        QToolButton#navegar:disabled {{ color: #555; }}
        QToolButton#segmento_esq, QToolButton#segmento_dir {{ background: #2c2f34; border: 1px solid #3c4046;
                                  padding: 4px 12px; }}
        QToolButton#segmento_esq {{ border-top-left-radius: 6px; border-bottom-left-radius: 6px; }}
        QToolButton#segmento_dir {{ border-top-right-radius: 6px; border-bottom-right-radius: 6px; border-left: none; }}
        QToolButton#segmento_esq:checked, QToolButton#segmento_dir:checked {{ background: {COR_DESTAQUE}; color: white;
                                  border-color: {COR_DESTAQUE}; font-weight: bold; }}
        QSlider::groove:horizontal {{ height: 4px; background: #3c4046; border-radius: 2px; }}
        QSlider::sub-page:horizontal {{ background: {COR_DESTAQUE}; border-radius: 2px; }}
        QSlider::handle:horizontal {{ background: white; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
        QLabel#previa {{ background: #16181b; border: 1px solid #33363b; border-radius: 8px; color: #8a8f96; }}
        QToolButton#mais {{ background: {COR_DESTAQUE}; color: white; border: none; border-radius: 5px;
                            font-weight: bold; font-size: 16px; min-width: 28px; min-height: 26px; }}
        QComboBox QAbstractItemView {{ background: #26292d; selection-background-color: {COR_DESTAQUE}; selection-color: #ffffff; }}
        QLineEdit, QDoubleSpinBox {{ selection-background-color: {COR_DESTAQUE}; selection-color: #ffffff; }}
        QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 20px; border: none; background: transparent;
                                                                  subcontrol-origin: border; }}
        QDoubleSpinBox::up-button {{ subcontrol-position: top right; }}
        QDoubleSpinBox::down-button {{ subcontrol-position: bottom right; }}
        QDoubleSpinBox::up-arrow {{ image: url({seta_cima}); width: 9px; height: 9px; }}
        QDoubleSpinBox::down-arrow, QComboBox::down-arrow {{ image: url({seta_baixo}); width: 9px; height: 9px; }}
        QComboBox::drop-down {{ border: none; width: 22px; }}
        QCheckBox::indicator, QListWidget::indicator {{ width: 14px; height: 14px; border-radius: 4px;
                                                        border: 1px solid #5c6066; background: #15171a; }}
        QCheckBox::indicator:hover, QListWidget::indicator:hover {{ border-color: {COR_DESTAQUE}; }}
        QCheckBox::indicator:checked, QListWidget::indicator:checked {{ background: {COR_DESTAQUE};
                                                        border-color: {COR_DESTAQUE}; image: url({marcado}); }}
        QPushButton#principal:disabled {{ background: #26423f; color: #7d838a; }}
        QMenu::separator {{ height: 1px; background: #3c4046; margin: 4px 8px; }}
        QMenu::item:disabled {{ color: #666; }}
        QStatusBar {{ background: #17191c; color: #9aa0a6; }}
        QFrame#painel {{ background: #1b1e21; border: 1px solid #2a2e33; border-radius: 10px; }}
        QFrame#lateral {{ background: #141618; border-left: 1px solid #24272b; }}
        QFrame#trilho {{ background: #121416; border-left: 1px solid #24272b; }}
        QToolButton#trilho {{ background: transparent; border: none; border-radius: 10px; }}
        QToolButton#trilho:hover {{ background: #25282c; }}
        QToolButton#trilho:checked {{ background: #173b37; }}
        QFrame#cartao_lateral {{ background: #1d2023; border: 1px solid #272b2f; border-radius: 12px; }}
        QPushButton#cab_cartao {{ background: transparent; border: none; text-align: left; min-height: 0; font-weight: bold;
                                  padding: 6px 0; color: #e6e8ea; }}
        QPushButton#cab_cartao:hover {{ color: {COR_DESTAQUE}; }}
        QFrame#rodape_lateral {{ border-top: 1px solid #24272b; }}
        QPushButton#destaque {{ background: #173b37; color: #5fe0cf; border: 1px solid {COR_DESTAQUE}; font-weight: bold; }}
        QPushButton#destaque:hover {{ background: #1d4a45; }}
        QToolButton#topo_cmd {{ background: transparent; border: none; border-radius: 7px; padding: 5px 9px;
                                color: #d7dade; }}
        QToolButton#topo_cmd:hover {{ background: #2c3035; }}
        QToolButton#topo_cmd:disabled {{ color: #5c6066; }}
        QToolButton#topo_cmd::menu-indicator {{ image: none; width: 0; }}
        QListWidget#lista_pecas::item {{ padding: 6px; border-radius: 8px; }}
        QFrame#nav_bib {{ background: #141618; border-right: 1px solid #24272b; }}
        QPushButton#item_nav {{ background: transparent; border: none; border-radius: 6px; text-align: left;
                                padding: 7px 10px; color: #c9cdd2; }}
        QPushButton#item_nav:hover {{ background: #25282c; }}
        QPushButton#item_nav[ativo="true"] {{ background: #173b37; color: white; }}
        QLabel#secao_nav {{ color: #7d838a; font-size: 11px; letter-spacing: 1px; padding: 14px 10px 4px 10px; }}
        QLabel#secao_lateral {{ color: #7d838a; font-size: 11px; letter-spacing: 1px; padding: 2px 0 4px 0; }}
        QListWidget#lista_nav, QTreeWidget#arvore_nav {{ background: transparent; border: none; padding: 0; }}
        QListWidget#lista_nav::item {{ padding: 6px 8px; border-radius: 6px; color: #c9cdd2; }}
        QListWidget#lista_nav::item:hover {{ background: #25282c; }}
        QTreeWidget#arvore_nav::item, QTreeWidget#arvore_nav::item:hover, QTreeWidget#arvore_nav::item:selected {{
            background: transparent; border: none; padding: 0; }}
        QFrame#barra_comandos {{ background: #17191c; border: none; border-top: 1px solid #2a2e33;
                                 border-bottom: 1px solid #2a2e33; }}
        QFrame#topo_bib {{ background: #121416; }}
        QLabel#titulo_painel {{ color: #c9cdd2; font-size: 12px; padding: 2px 4px; }}
        QToolButton#cmd_novo {{ background: {COR_DESTAQUE}; color: #06201d; font-weight: bold; border: none;
                                border-radius: 7px; padding: 6px 12px; }}
        QToolButton#cmd_novo:hover {{ background: #00c4ae; }}
        QToolButton#cmd_novo::menu-indicator, QToolButton#cmd_texto::menu-indicator {{ image: none; width: 0; }}
        QToolButton#cmd_icone {{ background: transparent; border: none; border-radius: 7px; padding: 6px; }}
        QToolButton#cmd_icone:hover {{ background: #2c3035; }}
        QToolButton#cmd_texto {{ background: transparent; border: none; border-radius: 7px; padding: 6px 10px;
                                 color: #d7dade; }}
        QToolButton#cmd_texto:hover {{ background: #2c3035; }}
        QToolButton#nav_endereco {{ background: #23272b; border: 1px solid #33383d; border-radius: 8px;
                                    min-width: 30px; min-height: 28px; }}
        QToolButton#nav_endereco:hover {{ border-color: {COR_DESTAQUE}; }}
        QToolButton#nav_endereco:disabled {{ background: #1b1e21; border-color: #26292d; }}
        QFrame#endereco {{ background: #1f2225; border: 1px solid #2c3035; border-radius: 8px; min-height: 30px; }}
        QFrame#rodape_bib {{ border-top: 1px solid #24272b; }}
        QFrame#detalhes_bib {{ background: #141618; border-left: 1px solid #24272b; }}
        QLabel#previa {{ background: #1d2023; border: 1px solid #2a2e33; border-radius: 12px; color: #8a9097; }}
        QLabel#chip {{ background: #23272b; color: #c9cdd2; border-radius: 5px; padding: 3px 8px; font-size: 11px; }}
        QLabel#chip_destaque {{ background: #173b37; color: #5fe0cf; border-radius: 5px; padding: 3px 8px;
                                font-size: 11px; font-weight: bold; }}
        QPushButton#plano {{ background: transparent; border: none; color: #9aa0a6; }}
        QPushButton#plano:hover {{ color: white; }}
        QListWidget#grade {{ background: #1b1e21; border: none; }}
        QListWidget#grade::item, QListWidget#grade::item:hover, QListWidget#grade::item:selected {{ background: transparent; border: none; }}
        QFrame#painel[ativo="true"] {{ border: 1px solid {COR_DESTAQUE}; }}
        QWidget#cab_painel QTabBar::tab {{ padding: 5px 6px 5px 12px; margin-right: 2px; min-width: 60px; font-size: 12px; }}
        QLabel#numero_painel {{ color: {COR_DESTAQUE}; font-size: 16px; font-weight: bold; padding: 0 2px; }}
        QToolButton#mais_aba {{ background: transparent; border: 1px solid #3c4046; border-radius: 6px;
                                font-weight: bold; min-width: 24px; min-height: 22px; }}
        QToolButton#mais_aba:hover {{ border-color: {COR_DESTAQUE}; }}
        QToolButton#segmento_meio {{ background: #2c2f34; border: 1px solid #3c4046; border-left: none; padding: 4px 12px; }}
        QToolButton#segmento_meio:checked {{ background: {COR_DESTAQUE}; border-color: {COR_DESTAQUE}; }}
        QToolButton#ferramenta {{ background: #2c2f34; border: 1px solid #3c4046; border-radius: 6px; padding: 5px 10px; }}
        QToolButton#ferramenta:hover {{ border-color: {COR_DESTAQUE}; }}
        QToolButton#ferramenta:disabled {{ color: #5c6066; border-color: #2c2f34; }}
        QFrame#aviso {{ background: #26292d; border: 1px solid {COR_DESTAQUE}; border-radius: 8px; }}
        QToolButton#fechar_aviso {{ background: transparent; border: none; color: #8a8f96; padding: 4px 8px; }}
        QToolButton#fechar_aviso:hover {{ color: white; }}
        QLineEdit#editor_nome {{ background: #15171a; border: 1px solid {COR_DESTAQUE}; padding: 2px 4px; }}
        QSplitter::handle {{ background: transparent; }}
        QSplitter#div_lateral::handle {{ background: #141618; }}
        QSplitter::handle:hover, QSplitter#div_lateral::handle:hover {{ background: rgba(0,174,155,90); border-radius: 3px; }}
        QTreeWidget {{ background: #15171a; border: 1px solid #33363b; border-radius: 8px; padding: 4px; }}
        QTreeWidget::item {{ padding: 4px; }}
        QTreeWidget::item:selected {{ background: rgba(0,174,155,110); color: white; }}
        QProgressBar {{ background: #15171a; border: 1px solid #3c4046; border-radius: 5px; text-align: center; }}
        QProgressBar::chunk {{ background: {COR_DESTAQUE}; border-radius: 4px; }}
        QFrame#chave_tela {{ background: #0f1113; border: 1px solid #2a2e33; border-radius: 9px; }}
        QToolButton#parte_chave {{ background: transparent; border: none; border-radius: 6px; padding: 4px 11px; color: #c9cdd2; }}
        QToolButton#parte_chave:hover:!checked {{ background: #25282c; }}
        QToolButton#parte_chave:checked {{ background: {COR_DESTAQUE}; color: white; }}
        QToolButton#botao_ir {{ background: #173b37; color: #5fe0cf; border: 1px solid #1d4a45; border-radius: 8px;
                                padding: 5px 13px; font-weight: bold; }}
        QToolButton#botao_ir:hover {{ background: #1d4a45; }}
        QFrame#trilho_tela {{ background: #101214; border-right: 1px solid #24272b; }}
        QToolButton#item_trilho {{ background: transparent; border: none; border-radius: 10px; font-size: 11px; color: #c9cdd2; padding: 4px 0; }}
        QToolButton#item_trilho:hover {{ background: #25282c; }}
        QToolButton#item_trilho:checked {{ background: #173b37; color: #5fe0cf; font-weight: bold; }}
        QToolButton#opcao_troca {{ background: transparent; border: none; border-radius: 9px; padding: 5px 0; color: #8a9097; font-size: 12px; }}
        QToolButton#opcao_troca:hover {{ background: #25282c; }}
        QToolButton#opcao_troca:checked {{ background: #16302d; color: #5fe0cf; font-weight: bold; }}
        QLabel#titulo_lateral {{ color: #eceef0; font-size: 17px; font-weight: bold; }}
        QPushButton#tracejado {{ background: transparent; border: 1px dashed #4a5057; border-radius: 9px; padding: 8px 10px; color: #c9cdd2; }}
        QPushButton#tracejado:hover {{ border-color: {COR_DESTAQUE}; color: #5fe0cf; }}
        QTreeWidget#arvore_nav::branch {{ background: transparent; image: none; border-image: none; }}
        QTreeWidget#arvore_nav::branch:has-children:closed {{ image: url({seta_dir}); }}
        QTreeWidget#arvore_nav::branch:has-children:open {{ image: url({seta_baixo}); }}
        QTabBar::close-button {{ image: url({fechar}); subcontrol-position: right; width: 14px; height: 14px; border-radius: 4px; margin: 2px; }}
        QTabBar::close-button:hover {{ background: #4a5057; }}
        QWidget#cab_painel QTabBar::tab:selected {{ background: #2c3136; color: #eceef0; border-bottom: 2px solid {COR_DESTAQUE}; }}
        QWidget#cab_painel QTabBar::tab:!selected {{ background: transparent; color: #9aa0a6; }}
        QWidget#cab_painel QTabBar::tab:hover:!selected {{ background: #202428; color: #eceef0; }}
        QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
        QScrollBar::handle:vertical {{ background: #3c4248; border-radius: 4px; min-height: 36px; margin: 2px; }}
        QScrollBar::handle:vertical:hover {{ background: #5c6066; }}
        QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
        QScrollBar::handle:horizontal {{ background: #3c4248; border-radius: 4px; min-width: 36px; margin: 2px; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
        QLabel#medidor {{ background: rgba(20,22,25,170); color: #b8bdc3; border-radius: 6px; padding: 4px 9px; font-size: 12px; }}
        QFrame#carregando {{ background: #1b1e21; border: 1px solid {COR_DESTAQUE}; border-radius: 12px; }}
        QLabel#nota {{ color: #8a8f96; font-size: 15px; }}
        QLabel#erro {{ color: #ff7a7a; }}
        QLabel#dica3d {{ color: #9aa0a6; font-size: 18px; background: transparent; }}
    """))


# ---------------------------------------------------------------------------
#  Registro de erros (para descobrir problemas sem ver o console)
# ---------------------------------------------------------------------------
API_ULTIMA_VERSAO = "https://api.github.com/repos/DarkDragonal/meshdeck/releases/latest"


def _numeros_versao(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:4])


def versao_mais_nova(a, b):
    """True se a versão a é mais nova que b ("1.8.1" > "1.8")."""
    na, nb = _numeros_versao(a), _numeros_versao(b)
    n = max(len(na), len(nb))
    return na + (0,) * (n - len(na)) > nb + (0,) * (n - len(nb))


class Atualizacoes(QObject):
    """Pergunta ao GitHub qual é a versão mais nova (em segundo plano, sem travar a janela)."""
    resultado = Signal(object)   # {"versao", "link"} ou {"erro"}

    def procurar(self):
        def tarefa():
            try:
                pedido = urllib.request.Request(API_ULTIMA_VERSAO, headers={
                    "Accept": "application/vnd.github+json", "User-Agent": f"{APP_NOME}/{VERSAO}"})
                with urllib.request.urlopen(pedido, timeout=8) as r:
                    dados = json.loads(r.read().decode("utf-8"))
                versao = str(dados.get("tag_name", "")).lstrip("vV")
                if not versao:
                    raise ValueError("sem tag_name")
                self.resultado.emit({"versao": versao, "link": dados.get("html_url") or LINK_GITHUB})
            except Exception as ex:
                self.resultado.emit({"erro": repr(ex)})
        threading.Thread(target=tarefa, daemon=True).start()


def instalado_pela_loja():
    """True quando o programa roda como pacote MSIX (versão da Microsoft Store)."""
    if sys.platform != "win32":
        return False
    try:
        tamanho = ctypes.c_uint32(0)
        # 15700 = APPMODEL_ERROR_NO_PACKAGE (programa comum, fora da loja)
        return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(tamanho), None) != 15700
    except Exception:
        return False


def _registrar_erro(texto):
    """Anota um problema no erros.log sem interromper o programa."""
    try:
        with open(os.path.join(pasta_dados(), "erros.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + texto + "\n")
    except Exception:
        pass


def _gancho_erros(tipo, valor, tb):
    texto = "".join(traceback.format_exception(tipo, valor, tb))
    try:
        with open(os.path.join(pasta_dados(), "erros.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + texto + "\n")
    except Exception:
        pass
    try:
        QMessageBox.critical(None, nome_app(), f"{T('Aconteceu um erro inesperado:')}\n\n{valor}\n\n"
                                             f"{T('Detalhes salvos em:')}\n{os.path.join(pasta_dados(), 'erros.log')}")
    except Exception:
        pass


def _limpar_temporarios():
    import tempfile
    for sub in ("zip", "miniaturas"):
        shutil.rmtree(os.path.join(tempfile.gettempdir(), "VisualizadorSTL", sub), ignore_errors=True)


def main():
    sys.excepthook = _gancho_erros
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DarkDragonal.MeshDeck")
        except Exception:
            pass
    _limpar_temporarios()

    QSurfaceFormat.setDefaultFormat(formato_gl())
    sys.setswitchinterval(0.002)   # a janela responde mais rápido enquanto há contas em segundo plano

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NOME)
    # idioma: o escolhido em Configurações, ou o do Windows na primeira vez
    cfg = abrir_cfg()
    codigo = str(cfg.value("idioma", "")) or idiomas.detectar(QLocale.system().name())
    idiomas.definir(codigo)
    QLocale.setDefault(QLocale(idiomas.LOCALES_QT[idiomas.atual()]))
    Tema.escolher(str(cfg.value("tema", "sistema")))
    aplicar_tema(app)
    icone = caminho_recurso("icone.ico")
    if os.path.isfile(icone):
        app.setWindowIcon(QIcon(icone))

    janela = Janela()
    janela.show()

    arquivos = [a for a in sys.argv[1:] if os.path.isfile(a)]
    if arquivos:
        QTimer.singleShot(50, lambda: janela.abrir(arquivos, substituir=True))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
