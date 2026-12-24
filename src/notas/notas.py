#!/usr/bin/env python3
"""Notas: o app Notas do macOS (Sequoia), só local.

- Três painéis: Pastas (Notas, pastas suas, Notas Rápidas e Apagadas Recentemente, que guarda 30 dias), a lista
  (título, data, primeira linha e miniatura; Fixadas no alto; grupos Hoje / Ontem / 7 Dias...) e o editor.
  Visualizar como Lista (⌘1) ou Galeria (⌘2).
- Editor: estilos do Notas (Título ⇧⌘T, Cabeçalho ⇧⌘H, Subcabeçalho ⇧⌘J, Corpo ⇧⌘B, Monoespaçado ⇧⌘M),
  listas com marcadores, tracejada e numerada (⇧⌘7/8/9), checklist (⇧⌘L, ⇧⌘U marca) com "Mover Itens
  Marcados para o Fim", tabelas (⌥⌘T), imagens coladas ou arrastadas, links (⌘K e endereços digitados) e as cores
  de destaque do Sequoia. A primeira linha é o título.
- Buscar na nota (⌘F) e em todas (⌥⌘F), Fixar Nota, Ordenar por edição/criação/título, Imprimir (⌘P),
  Exportar como PDF, Texto (.txt) e Markdown (.md); Importar .txt, .md e .html.
- Dados em ~/.local/share/pomar/notas (SQLite em WAL, gravação automática; imagens em anexos/). Sem nuvem.
- Nota Rápida: macbook-notas --nota-rapida abre uma janelinha flutuante (pasta Notas Rápidas).
- Trancar notas com senha: não há (fica para depois, por segurança).
"""
import html as H
import json
import os
import re
import sqlite3
import sys
import time
import uuid
from datetime import date, datetime, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(AQUI, '..', 'comum'),):
    if _p not in sys.path:
        sys.path.append(_p)
try:
    import macmenu
except ImportError:
    macmenu = None

from PyQt5.QtCore import (QEvent, QFileSystemWatcher, QMimeData, QPointF, QRectF, QSize, QTimer, QUrl, Qt,  # noqa
                          pyqtSignal)
from PyQt5.QtGui import (QBrush, QColor, QDesktopServices, QFont, QFontDatabase, QFontMetrics, QIcon, QImage,  # noqa
                         QKeySequence, QPainter, QPainterPath, QPalette, QPen, QPixmap, QPolygonF, QTextBlockFormat,
                         QTextCharFormat, QTextCursor, QTextDocument, QTextDocumentFragment, QTextFormat, QTextFrameFormat, QTextImageFormat, QTextLength,
                         QTextListFormat, QTextTableFormat)
from PyQt5.QtNetwork import QLocalServer, QLocalSocket   # noqa: E402
from PyQt5.QtWidgets import (QAbstractItemView, QAction, QApplication, QDialog, QDialogButtonBox,  # noqa: E402
                             QFileDialog, QFormLayout, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                             QListView, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                             QPushButton, QSplitter, QStyle, QStyledItemDelegate, QTextEdit, QToolButton,
                             QVBoxLayout, QWidget)

__version__ = '1.0.0'
APP_ID = 'macbook-notas'
APP_NOME = 'Notas'
AMARELO = QColor('#E5A800')
AZUL = QColor('#0A84FF')
CFG_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
APARENCIA = os.path.join(CFG_DIR, 'macbook-aparencia')
CONFIG = os.path.join(CFG_DIR, 'macbook-notas.json')
DIAS_LIXO = 30
PASTA_NOTAS, PASTA_RAPIDAS, APAGADAS = 'notas', 'rapidas', 'apagadas'
# Cores de destaque do Sequoia (Formatar ▸ Destaque)
DESTAQUES = [('Roxo', '#AF52DE'), ('Rosa', '#FF2D55'), ('Laranja', '#FF9500'), ('Menta', '#00C7BE'),
             ('Azul', '#0A84FF')]
# Estilos de parágrafo: nome, rótulo, px, peso, nível do cabeçalho
ESTILOS = [('titulo', 'Título', 24, QFont.Bold, 1), ('cabecalho', 'Cabeçalho', 19, QFont.Bold, 2),
           ('subcabecalho', 'Subcabeçalho', 16, QFont.DemiBold, 3), ('corpo', 'Corpo', 14, QFont.Normal, 0),
           ('mono', 'Monoespaçado', 13, QFont.Normal, 0)]
TAM_CORPO = 14
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro',
         'novembro', 'dezembro']
SEMANA = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']
SERVIDOR = None


def servidor():
    return os.environ.get('MACBOOK_NOTAS_SERVIDOR') or f'{APP_ID}-{os.getuid()}'


def dir_dados():
    d = os.environ.get('POMAR_NOTAS_DADOS')
    if not d:
        base = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
        d = os.path.join(base, 'pomar', 'notas')
    os.makedirs(os.path.join(d, 'anexos'), exist_ok=True)
    return d


def tema_escuro():
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


def cores():
    if tema_escuro():
        c = dict(fundo='#1e1e1e', lateral='#2b2a2d', lista='#232325', texto='#f2f2f4', sub='#98989d',
                 fraco='#5c5c60', linha='#38383a', sel='#46464a', selfoco='#7d6620', campo='#3a393c',
                 barra='#2a2a2c', papel='#1e1e1e')
    else:
        c = dict(fundo='#ffffff', lateral='#e9e7ea', lista='#f7f7f8', texto='#1c1c1e', sub='#8a8a8e',
                 fraco='#c7c7cc', linha='#e2e2e6', sel='#dcdcdf', selfoco='#fbd85d', campo='#dcdadd',
                 barra='#f2f1f3', papel='#ffffff')
    return {k: QColor(v) for k, v in c.items()}


def css(c):
    return f'rgba({c.red()},{c.green()},{c.blue()},{c.alphaF():.3f})'


def paleta():
    escuro = tema_escuro()
    c = cores()
    p = QPalette()
    for papel, k in ((QPalette.Window, 'fundo'), (QPalette.Base, 'papel'), (QPalette.AlternateBase, 'lista'),
                     (QPalette.Button, 'campo'), (QPalette.ToolTipBase, 'barra')):
        p.setColor(papel, c[k])
    for papel in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText, QPalette.ToolTipText):
        p.setColor(papel, c['texto'])
    p.setColor(QPalette.PlaceholderText, c['sub'])
    p.setColor(QPalette.Highlight, QColor('#6b5a24') if escuro else QColor('#fbe7a1'))
    p.setColor(QPalette.HighlightedText, c['texto'])
    p.setColor(QPalette.Link, AMARELO if escuro else QColor('#b07d00'))
    return p


def fonte(px, peso=QFont.Normal):
    f = QFont()
    f.setPixelSize(px)
    f.setWeight(peso)
    return f


def familia_mono():
    for n in ('Menlo', 'SF Mono', 'JetBrains Mono', 'DejaVu Sans Mono', 'Noto Sans Mono', 'Liberation Mono'):
        if n in QFontDatabase().families():
            return n
    return 'monospace'


def ler_cfg():
    try:
        with open(CONFIG, encoding='utf-8') as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_cfg(d):
    try:
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(CONFIG + '.tmp', CONFIG)
    except OSError:
        pass


# ---------------------------------------------------------------- textos

def titulo_de(texto):
    for l in (texto or '').split('\n'):
        l = l.replace('\ufffc', '').strip()
        if l:
            return l[:120]
    return ''


def previa_de(texto):
    vistas = 0
    for l in (texto or '').split('\n'):
        l = l.replace('\ufffc', '').strip()
        if l:
            vistas += 1
            if vistas == 2:
                return l[:200]
    return ''


def sem_acento(s):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFD', (s or '').lower()) if unicodedata.category(c) != 'Mn')


def data_curta(ts, agora=None):
    """Como na lista do Notas: '10:30' (hoje), 'Ontem', 'segunda-feira' (na semana), '05/01/26'."""
    if not ts:
        return ''
    agora = agora or datetime.now()
    d = datetime.fromtimestamp(ts)
    dif = (agora.date() - d.date()).days
    if dif == 0:
        return d.strftime('%H:%M')
    if dif == 1:
        return 'Ontem'
    if 1 < dif < 7:
        return SEMANA[d.weekday()]
    return d.strftime('%d/%m/%y')


def data_longa(ts):
    d = datetime.fromtimestamp(ts)
    return f'{d.day} de {MESES[d.month - 1]} de {d.year} às {d.strftime("%H:%M")}'


def grupo_data(ts, agora=None):
    """Grupos da lista: Hoje, Ontem, 7 Dias Anteriores, 30 Dias Anteriores, o mês ou o ano."""
    agora = agora or datetime.now()
    d = datetime.fromtimestamp(ts)
    dif = (agora.date() - d.date()).days
    if dif <= 0:
        return 'Hoje'
    if dif == 1:
        return 'Ontem'
    if dif <= 7:
        return '7 Dias Anteriores'
    if dif <= 30:
        return '30 Dias Anteriores'
    if d.year == agora.year:
        return MESES[d.month - 1].capitalize()
    return str(d.year)


def primeira_imagem(html):
    m = re.search(r'<img[^>]+src="anexo:([^"]+)"', html or '')
    return m.group(1) if m else None


# ---------------------------------------------------------------- armazenamento

class Banco:
    """SQLite em WAL (gravações atômicas: uma queda no meio não corrompe nada)."""

    def __init__(self, pasta=None):
        self.dir = pasta or dir_dados()
        os.makedirs(os.path.join(self.dir, 'anexos'), exist_ok=True)
        self.anexos = os.path.join(self.dir, 'anexos')
        self.db = sqlite3.connect(os.path.join(self.dir, 'notas.db'), timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS pastas (id TEXT PRIMARY KEY, nome TEXT NOT NULL, criada REAL, ordem INTEGER);
            CREATE TABLE IF NOT EXISTS notas (id TEXT PRIMARY KEY, pasta TEXT NOT NULL, html TEXT DEFAULT '',
                texto TEXT DEFAULT '', titulo TEXT DEFAULT '', marcas TEXT DEFAULT '[]', criada REAL, editada REAL,
                fixada INTEGER DEFAULT 0, apagada REAL, pasta_antes TEXT);
            CREATE INDEX IF NOT EXISTS notas_pasta ON notas(pasta);
        ''')
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO pastas VALUES (?, 'Notas', ?, 0)", (PASTA_NOTAS, time.time()))

    def versao(self):
        return self.db.execute('PRAGMA data_version').fetchone()[0]

    # ---------- pastas
    def pastas(self):
        """[{id, nome, conta}] na ordem: Notas, as suas (alfabética) e Notas Rápidas."""
        r = [dict(x) for x in self.db.execute('SELECT id, nome FROM pastas')]
        conta = dict(self.db.execute('SELECT pasta, COUNT(*) FROM notas WHERE apagada IS NULL GROUP BY pasta')
                     .fetchall())
        for x in r:
            x['conta'] = conta.get(x['id'], 0)
        ordem = {PASTA_NOTAS: 0, PASTA_RAPIDAS: 2}
        r.sort(key=lambda x: (ordem.get(x['id'], 1), sem_acento(x['nome'])))
        return r

    def pasta(self, ident):
        x = self.db.execute('SELECT id, nome FROM pastas WHERE id=?', (ident,)).fetchone()
        return dict(x) if x else None

    def nova_pasta(self, nome, ident=None):
        nome = (nome or '').strip() or 'Nova Pasta'
        existentes = {x['nome'] for x in self.pastas()}
        base, n = nome, 2
        while nome in existentes:
            nome, n = f'{base} {n}', n + 1
        ident = ident or uuid.uuid4().hex[:12]
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO pastas VALUES (?, ?, ?, 1)', (ident, nome, time.time()))
        return ident

    def renomear_pasta(self, ident, nome):
        if nome.strip():
            with self.db:
                self.db.execute('UPDATE pastas SET nome=? WHERE id=?', (nome.strip(), ident))

    def apagar_pasta(self, ident):
        """As notas da pasta vão para Apagadas Recentemente; a pasta Notas não se apaga."""
        if ident == PASTA_NOTAS:
            return False
        agora = time.time()
        with self.db:
            self.db.execute('UPDATE notas SET apagada=?, pasta_antes=pasta WHERE pasta=? AND apagada IS NULL',
                            (agora, ident))
            self.db.execute('UPDATE notas SET pasta=? WHERE pasta=?', (PASTA_NOTAS, ident))
            self.db.execute('UPDATE notas SET pasta_antes=? WHERE pasta_antes=?', (PASTA_NOTAS, ident))
            self.db.execute('DELETE FROM pastas WHERE id=?', (ident,))
        return True

    def conta_apagadas(self):
        return self.db.execute('SELECT COUNT(*) FROM notas WHERE apagada IS NOT NULL').fetchone()[0]

    # ---------- notas
    def notas(self, pasta=PASTA_NOTAS, busca='', ordem='editada'):
        """Notas de uma pasta (ou APAGADAS, ou None = todas), fixadas primeiro, na ordem pedida."""
        sql = 'SELECT id, pasta, titulo, texto, html, criada, editada, fixada, apagada FROM notas WHERE '
        args = []
        if pasta == APAGADAS:
            sql += 'apagada IS NOT NULL'
        else:
            sql += 'apagada IS NULL'
            if pasta:
                sql += ' AND pasta=?'
                args.append(pasta)
        r = [dict(x) for x in self.db.execute(sql, args)]
        if busca:
            termos = sem_acento(busca).split()
            r = [x for x in r if all(t in sem_acento(x['texto']) for t in termos)]
        if ordem == 'titulo':
            r.sort(key=lambda x: sem_acento(x['titulo'] or 'nova nota'))
        else:
            r.sort(key=lambda x: -(x['criada'] if ordem == 'criada' else x['editada']))
        if pasta != APAGADAS:
            r.sort(key=lambda x: 0 if x['fixada'] else 1)
        return r

    def nota(self, ident):
        x = self.db.execute('SELECT * FROM notas WHERE id=?', (ident,)).fetchone()
        if not x:
            return None
        d = dict(x)
        try:
            d['marcas'] = json.loads(d['marcas'] or '[]')
        except ValueError:
            d['marcas'] = []
        return d

    def nova_nota(self, pasta=PASTA_NOTAS, html='', texto='', marcas=None, quando=None):
        if pasta == PASTA_RAPIDAS and not self.pasta(PASTA_RAPIDAS):
            self.nova_pasta('Notas Rápidas', PASTA_RAPIDAS)
        if not self.pasta(pasta):
            pasta = PASTA_NOTAS
        ident = uuid.uuid4().hex[:16]
        agora = quando or time.time()
        with self.db:
            self.db.execute('INSERT INTO notas (id, pasta, html, texto, titulo, marcas, criada, editada) VALUES '
                            '(?, ?, ?, ?, ?, ?, ?, ?)', (ident, pasta, html, texto, titulo_de(texto),
                                                         json.dumps(marcas or []), agora, agora))
        return ident

    def gravar(self, ident, html, texto, marcas=None, quando=None):
        with self.db:
            self.db.execute('UPDATE notas SET html=?, texto=?, titulo=?, marcas=?, editada=? WHERE id=?',
                            (html, texto, titulo_de(texto), json.dumps(marcas or []), quando or time.time(),
                             ident))

    def fixar(self, ident, v=True):
        with self.db:
            self.db.execute('UPDATE notas SET fixada=? WHERE id=?', (1 if v else 0, ident))

    def mover(self, ident, pasta):
        if not self.pasta(pasta):
            return
        with self.db:
            self.db.execute('UPDATE notas SET pasta=?, apagada=NULL, pasta_antes=NULL WHERE id=?', (pasta, ident))

    def apagar(self, ident, agora=None):
        """Primeira vez: Apagadas Recentemente. Já apagada: some de vez (com os anexos)."""
        n = self.nota(ident)
        if not n:
            return
        if n['apagada']:
            self.destruir(ident)
            return
        with self.db:
            self.db.execute('UPDATE notas SET apagada=?, pasta_antes=pasta, fixada=0 WHERE id=?',
                            (agora or time.time(), ident))

    def recuperar(self, ident):
        n = self.nota(ident)
        if n:
            destino = n['pasta_antes'] if n['pasta_antes'] and self.pasta(n['pasta_antes']) else PASTA_NOTAS
            with self.db:
                self.db.execute('UPDATE notas SET apagada=NULL, pasta=?, pasta_antes=NULL WHERE id=?',
                                (destino, ident))

    def destruir(self, ident):
        n = self.nota(ident)
        with self.db:
            self.db.execute('DELETE FROM notas WHERE id=?', (ident,))
        if n:
            for a in re.findall(r'src="anexo:([^"/]+)"', n['html'] or ''):
                if not self.db.execute('SELECT 1 FROM notas WHERE html LIKE ?', (f'%anexo:{a}%',)).fetchone():
                    try:
                        os.remove(os.path.join(self.anexos, a))
                    except OSError:
                        pass

    def expirar(self, agora=None, dias=DIAS_LIXO):
        """Apaga de vez o que está em Apagadas Recentemente há mais de 30 dias."""
        limite = (agora or time.time()) - dias * 86400
        velhas = [x[0] for x in self.db.execute('SELECT id FROM notas WHERE apagada IS NOT NULL AND apagada < ?',
                                                (limite,))]
        for i in velhas:
            self.destruir(i)
        return len(velhas)

    def esvaziar_apagadas(self):
        for x in self.db.execute('SELECT id FROM notas WHERE apagada IS NOT NULL').fetchall():
            self.destruir(x[0])

    def guardar_imagem(self, img):
        """QImage → anexos/<id>.png (no máximo 2000 px de largura). Devolve o nome."""
        if img.width() > 2000:
            img = img.scaledToWidth(2000, Qt.SmoothTransformation)
        nome = uuid.uuid4().hex[:16] + '.png'
        tmp = os.path.join(self.anexos, nome + '.tmp')
        img.save(tmp, 'PNG')
        os.replace(tmp, os.path.join(self.anexos, nome))
        return nome

    def ultima_rapida(self):
        x = self.db.execute('SELECT id, editada FROM notas WHERE pasta=? AND apagada IS NULL ORDER BY editada DESC '
                            'LIMIT 1', (PASTA_RAPIDAS,)).fetchone()
        return dict(x) if x else None


# ---------------------------------------------------------------- símbolos

def glifo(p, nome, r, cor, larg=1.5):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    cor = QColor(cor)
    k = r.width() / 18
    p.setPen(QPen(cor, larg * k, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    P = lambda a, b: QPointF(x + a * w, y + b * h)       # noqa: E731
    if nome == 'pasta':
        c = QPainterPath(P(0.1, 0.28))
        c.lineTo(P(0.1, 0.8))
        c.lineTo(P(0.9, 0.8))
        c.lineTo(P(0.9, 0.36))
        c.lineTo(P(0.48, 0.36))
        c.lineTo(P(0.4, 0.24))
        c.lineTo(P(0.14, 0.24))
        c.closeSubpath()
        p.drawPath(c)
        p.drawLine(P(0.1, 0.42), P(0.9, 0.42))
    elif nome == 'lixo':
        p.drawLine(P(0.16, 0.26), P(0.84, 0.26))
        p.drawPolyline(QPolygonF([P(0.38, 0.26), P(0.4, 0.14), P(0.6, 0.14), P(0.62, 0.26)]))
        p.drawPolyline(QPolygonF([P(0.24, 0.26), P(0.3, 0.86), P(0.7, 0.86), P(0.76, 0.26)]))
        p.drawLine(P(0.43, 0.4), P(0.44, 0.72))
        p.drawLine(P(0.57, 0.4), P(0.56, 0.72))
    elif nome == 'rapida':
        p.drawRoundedRect(QRectF(x + 0.14 * w, y + 0.14 * h, 0.72 * w, 0.72 * h), 0.16 * w, 0.16 * w)
        p.drawPolyline(QPolygonF([P(0.54, 0.26), P(0.38, 0.54), P(0.56, 0.5), P(0.46, 0.76)]))
    elif nome == 'lateral':
        p.drawRoundedRect(QRectF(x + 0.08 * w, y + 0.2 * h, 0.84 * w, 0.62 * h), 0.12 * w, 0.12 * w)
        p.drawLine(P(0.38, 0.2), P(0.38, 0.82))
    elif nome == 'vislista':
        for yy in (0.3, 0.5, 0.7):
            p.drawLine(P(0.32, yy), P(0.86, yy))
            p.drawPoint(P(0.16, yy))
    elif nome == 'galeria':
        for a in (0.14, 0.54):
            for b in (0.14, 0.54):
                p.drawRoundedRect(QRectF(x + a * w, y + b * h, 0.32 * w, 0.32 * h), 0.06 * w, 0.06 * w)
    elif nome == 'escrever':
        p.drawPolyline(QPolygonF([P(0.56, 0.16), P(0.16, 0.16), P(0.16, 0.84), P(0.84, 0.84), P(0.84, 0.44)]))
        p.drawPolygon(QPolygonF([P(0.4, 0.6), P(0.42, 0.48), P(0.76, 0.14), P(0.86, 0.24), P(0.52, 0.58)]))
    elif nome == 'Aa':
        p.setPen(cor)
        p.setFont(fonte(int(h * 0.62), QFont.Medium))
        p.drawText(r, Qt.AlignCenter, 'Aa')
    elif nome == 'checklist':
        p.drawEllipse(QRectF(x + 0.08 * w, y + 0.12 * h, 0.3 * w, 0.3 * h))
        p.drawEllipse(QRectF(x + 0.08 * w, y + 0.58 * h, 0.3 * w, 0.3 * h))
        p.drawPolyline(QPolygonF([P(0.15, 0.28), P(0.22, 0.34), P(0.32, 0.2)]))
        p.drawLine(P(0.5, 0.27), P(0.92, 0.27))
        p.drawLine(P(0.5, 0.73), P(0.92, 0.73))
    elif nome == 'tabela':
        p.drawRoundedRect(QRectF(x + 0.1 * w, y + 0.16 * h, 0.8 * w, 0.68 * h), 0.1 * w, 0.1 * w)
        p.drawLine(P(0.1, 0.4), P(0.9, 0.4))
        p.drawLine(P(0.1, 0.62), P(0.9, 0.62))
        p.drawLine(P(0.4, 0.16), P(0.4, 0.84))
        p.drawLine(P(0.65, 0.16), P(0.65, 0.84))
    elif nome == 'imagem':
        p.drawRoundedRect(QRectF(x + 0.1 * w, y + 0.18 * h, 0.8 * w, 0.64 * h), 0.1 * w, 0.1 * w)
        p.drawPolyline(QPolygonF([P(0.16, 0.74), P(0.4, 0.48), P(0.58, 0.66), P(0.68, 0.56), P(0.86, 0.74)]))
        p.drawEllipse(P(0.68, 0.36), 0.06 * w, 0.06 * h)
    elif nome == 'link':
        p.drawRoundedRect(QRectF(x + 0.08 * w, y + 0.36 * h, 0.46 * w, 0.28 * h), 0.14 * w, 0.14 * w)
        p.drawRoundedRect(QRectF(x + 0.46 * w, y + 0.36 * h, 0.46 * w, 0.28 * h), 0.14 * w, 0.14 * w)
    elif nome == 'compartilhar':
        p.drawPolyline(QPolygonF([P(0.34, 0.38), P(0.2, 0.38), P(0.2, 0.88), P(0.8, 0.88), P(0.8, 0.38),
                                  P(0.66, 0.38)]))
        p.drawLine(P(0.5, 0.1), P(0.5, 0.6))
        p.drawPolyline(QPolygonF([P(0.36, 0.24), P(0.5, 0.1), P(0.64, 0.24)]))
    elif nome == 'busca':
        p.drawEllipse(QRectF(x + 0.16 * w, y + 0.16 * h, 0.5 * w, 0.5 * h))
        p.drawLine(P(0.6, 0.6), P(0.84, 0.84))
    elif nome == 'alfinete':
        p.setBrush(cor)
        p.drawEllipse(QRectF(x + 0.3 * w, y + 0.1 * h, 0.4 * w, 0.4 * h))
        p.drawLine(P(0.5, 0.5), P(0.5, 0.9))
    elif nome == 'abrir':
        p.drawRoundedRect(QRectF(x + 0.12 * w, y + 0.12 * h, 0.76 * w, 0.76 * h), 0.14 * w, 0.14 * w)
        p.drawLine(P(0.38, 0.62), P(0.66, 0.34))
        p.drawPolyline(QPolygonF([P(0.44, 0.34), P(0.66, 0.34), P(0.66, 0.56)]))
    p.restore()


def simbolo(nome, cor, tam=18):
    px = QPixmap(tam * 2, tam * 2)
    px.setDevicePixelRatio(2)
    px.fill(Qt.transparent)
    p = QPainter(px)
    glifo(p, nome, QRectF(0, 0, tam, tam), cor)
    p.end()
    return QIcon(px)


# ---------------------------------------------------------------- o editor

class Editor(QTextEdit):
    """QTextEdit com os estilos do Notas, checklists desenhadas como no Mac, imagens, links e tabelas."""
    alterado = pyqtSignal()

    def __init__(self, banco, pai=None):
        super().__init__(pai)
        self.banco = banco
        self.setAcceptRichText(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setViewportMargins(0, 0, 0, 0)
        self.document().setDocumentMargin(22)
        self.document().setIndentWidth(28)
        self.document().setDefaultFont(fonte(TAM_CORPO))
        self.setMouseTracking(True)
        self.carregando = False
        self.buscas = []
        self.textChanged.connect(self._mudou)

    def _mudou(self):
        if not self.carregando:
            self.alterado.emit()

    # ---------- anexos
    def loadResource(self, tipo, url):
        if url.scheme() == 'anexo':
            img = QImage(os.path.join(self.banco.anexos, os.path.basename(url.path())))
            if not img.isNull():
                return img
        return super().loadResource(tipo, url)

    def inserir_imagem(self, img):
        nome = self.banco.guardar_imagem(img)
        f = QTextImageFormat()
        f.setName('anexo:' + nome)
        larg = min(img.width(), max(120, self.viewport().width() - 60), 560)
        f.setWidth(larg)
        f.setHeight(img.height() * larg / max(1, img.width()))
        c = self.textCursor()
        c.insertImage(f)
        return nome

    def canInsertFromMimeData(self, m):
        return m.hasImage() or m.hasUrls() or super().canInsertFromMimeData(m)

    def insertFromMimeData(self, m):
        if m.hasImage():
            img = QImage(m.imageData())
            if not img.isNull():
                self.inserir_imagem(img)
                return
        if m.hasUrls() and not m.hasHtml():
            for u in m.urls():
                if u.isLocalFile():
                    img = QImage(u.toLocalFile())
                    if not img.isNull():
                        self.inserir_imagem(img)
                        self.textCursor().insertText('\n')
                        continue
                self.inserir_link(u.fileName() if u.isLocalFile() else u.toString(), u.toString())
                self.textCursor().insertText(' ')
            return
        super().insertFromMimeData(m)

    # ---------- links
    def inserir_link(self, texto, url):
        c = self.textCursor()
        f = QTextCharFormat()
        f.setAnchor(True)
        f.setAnchorHref(url)
        f.setForeground(self.palette().color(QPalette.Link))
        f.setFontUnderline(True)
        c.insertText(texto or url, f)
        c.setCharFormat(QTextCharFormat())
        self.setTextCursor(c)
        self.setCurrentCharFormat(self._formato_normal())

    def _formato_normal(self):
        f = QTextCharFormat()
        f.setAnchor(False)
        f.setAnchorHref('')
        f.setFontUnderline(False)
        f.clearForeground()
        return f

    def _autolink(self):
        """Ao digitar espaço/Enter depois de um endereço (https://... ou www....), ele vira link."""
        c = self.textCursor()
        b = c.block()
        antes = b.text()[:c.positionInBlock()]
        m = re.search(r'((?:https?://|www\.)[^\s]+)$', antes)
        if not m:
            return
        ini = b.position() + m.start(1)
        s = QTextCursor(self.document())
        s.setPosition(ini)
        s.setPosition(b.position() + m.end(1), QTextCursor.KeepAnchor)
        if s.charFormat().isAnchor():
            return
        url = m.group(1) if m.group(1).startswith('http') else 'https://' + m.group(1)
        f = QTextCharFormat()
        f.setAnchor(True)
        f.setAnchorHref(url)
        f.setForeground(self.palette().color(QPalette.Link))
        f.setFontUnderline(True)
        s.mergeCharFormat(f)
        self.setCurrentCharFormat(self._formato_normal())

    def mouseMoveEvent(self, e):
        self.viewport().setCursor(Qt.PointingHandCursor if self.anchorAt(e.pos()) or self.item_no_ponto(e.pos())
                                  else Qt.IBeamCursor)
        super().mouseMoveEvent(e)

    def item_no_ponto(self, pos):
        """O bloco de checklist cujo círculo está em `pos` (coordenadas do viewport), ou None."""
        b = self.cursorForPosition(pos).block()
        if not b.isValid() or b.blockFormat().marker() == QTextBlockFormat.MarkerType.NoMarker \
                or not b.layout().lineCount():
            return None
        r = self.document().documentLayout().blockBoundingRect(b)
        linha = b.layout().lineAt(0)
        x = r.x() + linha.x() - self.horizontalScrollBar().value()
        y = r.y() + linha.y() - self.verticalScrollBar().value()
        if x - 26 <= pos.x() <= x - 1 and y <= pos.y() <= y + linha.height():
            return b
        return None

    def mousePressEvent(self, e):
        self._press = e.pos()
        b = self.item_no_ponto(e.pos()) if e.button() == Qt.LeftButton and not self.isReadOnly() else None
        if b is not None:                                  # clique no círculo: marca/desmarca
            bf = b.blockFormat()
            bf.setMarker(QTextBlockFormat.MarkerType.Unchecked if bf.marker() == QTextBlockFormat.MarkerType.Checked
                         else QTextBlockFormat.MarkerType.Checked)
            QTextCursor(b).setBlockFormat(bf)
            self.viewport().update()
            self._marcou = True
            return
        self._marcou = False
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if getattr(self, '_marcou', False):
            self._marcou = False
            return
        super().mouseReleaseEvent(e)
        a = self.anchorAt(e.pos())
        if a and e.button() == Qt.LeftButton and (e.pos() - getattr(self, '_press', e.pos())).manhattanLength() < 4 \
                and not self.textCursor().hasSelection():
            QDesktopServices.openUrl(QUrl(a))

    # ---------- teclado
    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self._autolink()
        if k in (Qt.Key_Return, Qt.Key_Enter) and not e.modifiers() & Qt.ShiftModifier:
            c = self.textCursor()
            nivel = c.blockFormat().headingLevel()
            vazio_lista = c.block().textList() is not None and not c.block().text()
            super().keyPressEvent(e)
            c = self.textCursor()
            if vazio_lista:
                return
            if nivel:                                        # depois do título vem o corpo
                self._aplicar_estilo_bloco(c, 'corpo')
            elif c.blockFormat().marker() == QTextBlockFormat.MarkerType.Checked:
                bf = c.blockFormat()
                bf.setMarker(QTextBlockFormat.MarkerType.Unchecked)
                c.setBlockFormat(bf)
            return
        if k == Qt.Key_Tab and self.textCursor().block().textList() and not e.modifiers():
            self.recuar(1)
            return
        if k == Qt.Key_Backtab and self.textCursor().block().textList():
            self.recuar(-1)
            return
        super().keyPressEvent(e)

    # ---------- estilos
    def _e_mono(self, b):
        return b.blockFormat().background().style() != Qt.NoBrush and b.blockFormat().hasProperty(
            QTextFormat.BackgroundBrush)

    def _blocos(self, c=None):
        c = c or self.textCursor()
        doc = self.document()
        b = doc.findBlock(c.selectionStart())
        fim = doc.findBlock(c.selectionEnd())
        out = []
        while b.isValid():
            out.append(b)
            if b == fim:
                break
            b = b.next()
        return out

    def _aplicar_estilo_bloco(self, c, nome):
        _, _, px, peso, nivel = next(x for x in ESTILOS if x[0] == nome)
        bf = c.blockFormat()
        bf.setHeadingLevel(nivel)
        if nome == 'mono':
            bf.setBackground(QColor(128, 128, 128, 38))
            bf.setNonBreakableLines(True)
        else:
            bf.clearBackground()
            bf.setNonBreakableLines(False)
        bf.setTopMargin(6 if nivel else 0)
        bf.setBottomMargin(2 if nivel else 0)
        c.setBlockFormat(bf)
        b = c.block()

        def ajustar(f):
            f = QTextCharFormat(f)
            f.clearProperty(QTextFormat.FontPointSize)
            f.setProperty(QTextFormat.FontPixelSize, px)
            f.setFontWeight(peso)
            if nome == 'mono':
                f.setFontFamily(familia_mono())
            else:
                f.clearProperty(QTextFormat.FontFamily)
                f.clearProperty(QTextFormat.FontFamilies)
            return f
        trechos, it = [], b.begin()
        while not it.atEnd():
            fr = it.fragment()
            if fr.isValid() and not fr.charFormat().isImageFormat():
                trechos.append((fr.position(), fr.length(), fr.charFormat()))
            it += 1
        for pos, n, f in trechos:
            s = QTextCursor(self.document())
            s.setPosition(pos)
            s.setPosition(pos + n, QTextCursor.KeepAnchor)
            s.setCharFormat(ajustar(f))
        QTextCursor(b).setBlockCharFormat(ajustar(b.charFormat()))
        if b == self.textCursor().block():
            self.setCurrentCharFormat(ajustar(self.currentCharFormat()))

    def estilo(self, nome):
        """Formatar ▸ Título/Cabeçalho/... ou as listas e a checklist (a mesma lista de novo desfaz)."""
        c = self.textCursor()
        c.beginEditBlock()
        if nome in ('titulo', 'cabecalho', 'subcabecalho', 'corpo', 'mono'):
            for b in self._blocos(c):
                bc = QTextCursor(b)
                if b.textList():
                    b.textList().remove(b)
                    bf = bc.blockFormat()
                    bf.setMarker(QTextBlockFormat.MarkerType.NoMarker)
                    bf.setIndent(0)
                    bc.setBlockFormat(bf)
                self._aplicar_estilo_bloco(bc, nome)
        else:
            tipo = {'marcadores': QTextListFormat.ListDisc, 'tracejada': QTextListFormat.ListSquare,
                    'numerada': QTextListFormat.ListDecimal, 'checklist': QTextListFormat.ListDisc}[nome]
            atual = self.estilo_atual()
            blocos = self._blocos(c)
            if atual == nome:                               # desfaz a lista
                for b in blocos:
                    bc = QTextCursor(b)
                    if b.textList():
                        b.textList().remove(b)
                    bf = bc.blockFormat()
                    bf.setMarker(QTextBlockFormat.MarkerType.NoMarker)
                    bf.setIndent(0)
                    bc.setBlockFormat(bf)
            else:
                for b in blocos:
                    if b.blockFormat().headingLevel() or self._e_mono(b):
                        self._aplicar_estilo_bloco(QTextCursor(b), 'corpo')
                lf = QTextListFormat()
                lf.setStyle(tipo)
                lf.setIndent(max(1, blocos[0].textList().format().indent()) if blocos[0].textList() else 1)
                existente = blocos[0].textList()
                if existente:
                    existente.setFormat(lf)
                    lista = existente
                else:
                    lista = QTextCursor(blocos[0]).createList(lf)
                for b in blocos:
                    if b.textList() != lista:
                        if b.textList():
                            b.textList().remove(b)
                        lista.add(b)
                    bc = QTextCursor(b)
                    bf = bc.blockFormat()
                    if nome == 'checklist':
                        if bf.marker() == QTextBlockFormat.MarkerType.NoMarker:
                            bf.setMarker(QTextBlockFormat.MarkerType.Unchecked)
                    else:
                        bf.setMarker(QTextBlockFormat.MarkerType.NoMarker)
                    bc.setBlockFormat(bf)
        c.endEditBlock()
        self.viewport().update()

    def estilo_atual(self):
        b = self.textCursor().block()
        if b.textList():
            if b.blockFormat().marker() != QTextBlockFormat.MarkerType.NoMarker:
                return 'checklist'
            return {QTextListFormat.ListSquare: 'tracejada', QTextListFormat.ListDecimal: 'numerada'}.get(
                b.textList().format().style(), 'marcadores')
        n = b.blockFormat().headingLevel()
        if n:
            return ['titulo', 'cabecalho', 'subcabecalho'][min(n, 3) - 1]
        return 'mono' if self._e_mono(b) else 'corpo'

    def recuar(self, delta):
        c = self.textCursor()
        c.beginEditBlock()
        for b in self._blocos(c):
            bc = QTextCursor(b)
            if b.textList():
                lf = QTextListFormat(b.textList().format())
                n = lf.indent() + delta
                marca = b.blockFormat().marker()
                b.textList().remove(b)
                if n >= 1:
                    lf.setIndent(n)
                    bc.createList(lf)
                bf = bc.blockFormat()
                bf.setIndent(0)
                bf.setMarker(marca if n >= 1 else QTextBlockFormat.MarkerType.NoMarker)
                bc.setBlockFormat(bf)
            else:
                bf = bc.blockFormat()
                bf.setIndent(max(0, bf.indent() + delta))
                bc.setBlockFormat(bf)
        c.endEditBlock()

    # ---------- checklist
    def marcar_item(self):
        """⇧⌘U: marca/desmarca os itens da seleção."""
        for b in self._blocos():
            bf = b.blockFormat()
            if bf.marker() != QTextBlockFormat.MarkerType.NoMarker:
                bf.setMarker(QTextBlockFormat.MarkerType.Unchecked if bf.marker() ==
                             QTextBlockFormat.MarkerType.Checked else QTextBlockFormat.MarkerType.Checked)
                QTextCursor(b).setBlockFormat(bf)
        self.viewport().update()

    def _todos_itens(self):
        b, out = self.document().begin(), []
        while b.isValid():
            if b.blockFormat().marker() != QTextBlockFormat.MarkerType.NoMarker:
                out.append(b)
            b = b.next()
        return out

    def marcar_todos(self, v=True):
        c = QTextCursor(self.document())
        c.beginEditBlock()
        for b in self._todos_itens():
            bf = b.blockFormat()
            bf.setMarker(QTextBlockFormat.MarkerType.Checked if v else QTextBlockFormat.MarkerType.Unchecked)
            QTextCursor(b).setBlockFormat(bf)
        c.endEditBlock()
        self.viewport().update()

    def _sequencias(self):
        """Grupos de itens de checklist seguidos (cada grupo é reordenado sozinho)."""
        grupos, atual = [], []
        b = self.document().begin()
        while b.isValid():
            if b.blockFormat().marker() != QTextBlockFormat.MarkerType.NoMarker:
                atual.append(b)
            elif atual:
                grupos.append(atual)
                atual = []
            b = b.next()
        if atual:
            grupos.append(atual)
        return grupos

    @staticmethod
    def _trechos(b):
        """[(texto, QTextCharFormat)] de um bloco (o fragmento do Qt levaria a lista junto)."""
        out, it = [], b.begin()
        while not it.atEnd():
            fr = it.fragment()
            if fr.isValid():
                out.append((fr.text(), QTextCharFormat(fr.charFormat())))
            it += 1
        return out

    def _reescrever(self, b, trechos):
        s = QTextCursor(self.document())
        s.setPosition(b.position())
        s.setPosition(b.position() + b.length() - 1, QTextCursor.KeepAnchor)
        s.removeSelectedText()
        for texto, f in trechos:
            if f.isImageFormat():
                for _ in texto:
                    s.insertImage(f.toImageFormat())
            else:
                s.insertText(texto, f)

    def mover_marcados_para_o_fim(self):
        """Em cada sequência de itens, os marcados descem (na ordem em que estavam), com a formatação."""
        doc = self.document()
        c = QTextCursor(doc)
        c.beginEditBlock()
        for g in self._sequencias():
            itens = [(b.blockFormat().marker() == QTextBlockFormat.MarkerType.Checked, self._trechos(b),
                      b.blockFormat().marker()) for b in g]
            nova = [x for x in itens if not x[0]] + [x for x in itens if x[0]]
            if [id(x) for x in nova] == [id(x) for x in itens]:
                continue
            nums = [b.blockNumber() for b in g]
            for n, (_, trechos, marca) in zip(nums, nova):
                self._reescrever(doc.findBlockByNumber(n), trechos)
                b = doc.findBlockByNumber(n)
                bf = b.blockFormat()
                bf.setMarker(marca)
                QTextCursor(b).setBlockFormat(bf)
        c.endEditBlock()
        self.viewport().update()

    def apagar_marcados(self):
        c = QTextCursor(self.document())
        c.beginEditBlock()
        for b in reversed(self._todos_itens()):
            if b.blockFormat().marker() == QTextBlockFormat.MarkerType.Checked:
                s = QTextCursor(b)
                s.select(QTextCursor.BlockUnderCursor)
                if b.blockNumber() == 0:
                    s.movePosition(QTextCursor.NextBlock, QTextCursor.KeepAnchor)
                s.removeSelectedText()
        c.endEditBlock()

    def marcas(self):
        """[[nº do bloco, 1|2]]: o HTML do Qt não guarda o estado da checklist; vai ao lado, no banco."""
        out, b = [], self.document().begin()
        while b.isValid():
            m = b.blockFormat().marker()
            if m != QTextBlockFormat.MarkerType.NoMarker:
                out.append([b.blockNumber(), 2 if m == QTextBlockFormat.MarkerType.Checked else 1])
            b = b.next()
        return out

    def aplicar_marcas(self, marcas):
        for n, v in marcas or []:
            b = self.document().findBlockByNumber(int(n))
            if b.isValid() and b.textList():
                bf = b.blockFormat()
                bf.setMarker(QTextBlockFormat.MarkerType.Checked if v == 2 else QTextBlockFormat.MarkerType.Unchecked)
                QTextCursor(b).setBlockFormat(bf)

    # ---------- tabela
    def inserir_tabela(self, linhas=3, colunas=3):
        f = QTextTableFormat()
        f.setBorder(1)
        f.setBorderStyle(QTextFrameFormat.BorderStyle_Solid)
        f.setCellPadding(6)
        f.setCellSpacing(0)
        f.setBorderBrush(QBrush(QColor(128, 128, 128, 120)))
        f.setWidth(QTextLength(QTextLength.PercentageLength, 100))
        try:
            f.setBorderCollapse(True)
        except AttributeError:
            pass
        t = self.textCursor().insertTable(linhas, colunas, f)
        return t

    def tabela_atual(self):
        return self.textCursor().currentTable()

    def mudar_tabela(self, acao):
        t = self.tabela_atual()
        if not t:
            return
        cel = t.cellAt(self.textCursor())
        l, c = cel.row(), cel.column()
        if acao == 'linha_abaixo':
            t.insertRows(l + 1, 1)
        elif acao == 'linha_acima':
            t.insertRows(l, 1)
        elif acao == 'coluna_depois':
            t.insertColumns(c + 1, 1)
        elif acao == 'coluna_antes':
            t.insertColumns(c, 1)
        elif acao == 'apagar_linha':
            t.removeRows(l, 1) if t.rows() > 1 else None
        elif acao == 'apagar_coluna':
            t.removeColumns(c, 1) if t.columns() > 1 else None

    def contextMenuEvent(self, e):
        m = macmenu.menu_texto(self) if macmenu and hasattr(macmenu, 'menu_texto') else self.createStandardContextMenu()
        if self.tabela_atual():
            m.addSeparator()
            for k, n in (('linha_acima', 'Adicionar Linha Acima'), ('linha_abaixo', 'Adicionar Linha Abaixo'),
                         ('coluna_antes', 'Adicionar Coluna Antes'), ('coluna_depois', 'Adicionar Coluna Depois'),
                         ('apagar_linha', 'Apagar Linha'), ('apagar_coluna', 'Apagar Coluna')):
                m.addAction(n, lambda k=k: self.mudar_tabela(k))
        m.exec_(e.globalPos())

    # ---------- desenho das marcas (círculos da checklist, traço da lista tracejada)
    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        doc = self.document()
        lay = doc.documentLayout()
        dy = self.verticalScrollBar().value()
        dx = self.horizontalScrollBar().value()
        fundo = self.viewport().palette().color(QPalette.Base)
        cinza = QColor('#8e8e93')
        b = self.cursorForPosition(e.rect().topLeft()).block()
        b = b.previous() if b.previous().isValid() else b
        fim_y = e.rect().bottom() + dy
        while b.isValid():
            r = lay.blockBoundingRect(b)
            if r.top() > fim_y:
                break
            lst = b.textList()
            if lst is not None and b.layout().lineCount():
                linha = b.layout().lineAt(0)
                x = r.x() + linha.x() - dx
                cy = r.y() + linha.y() + linha.height() / 2 - dy
                m = b.blockFormat().marker()
                if m != QTextBlockFormat.MarkerType.NoMarker:
                    p.fillRect(QRectF(x - 24, cy - 10, 23, 20), fundo)
                    rr = QRectF(x - 21, cy - 8, 16, 16)
                    if m == QTextBlockFormat.MarkerType.Checked:
                        p.setPen(Qt.NoPen)
                        p.setBrush(AMARELO)
                        p.drawEllipse(rr)
                        p.setPen(QPen(QColor('white'), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                        p.drawPolyline(QPolygonF([QPointF(rr.x() + 4.3, rr.y() + 8.3), QPointF(rr.x() + 7, rr.y() + 11),
                                                  QPointF(rr.x() + 11.8, rr.y() + 5.4)]))
                    else:
                        p.setPen(QPen(cinza, 1.3))
                        p.setBrush(Qt.NoBrush)
                        p.drawEllipse(rr)
                elif lst.format().style() == QTextListFormat.ListSquare:
                    p.fillRect(QRectF(x - 22, cy - 8, 20, 16), fundo)
                    p.setPen(QPen(self.palette().color(QPalette.Text), 1.3))
                    p.drawLine(QPointF(x - 16, cy), QPointF(x - 8, cy))
            b = b.next()
        p.end()

    # ---------- busca na nota
    def destacar(self, termo):
        sel = []
        if termo:
            doc = self.document()
            c = QTextCursor(doc)
            f = QTextCharFormat()
            f.setBackground(QColor(255, 214, 10, 150))
            while True:
                c = doc.find(termo, c)
                if c.isNull():
                    break
                s = QTextEdit.ExtraSelection()
                s.cursor, s.format = c, f
                sel.append(s)
        self.buscas = sel
        self.setExtraSelections(sel)
        return len(sel)

    # ---------- carregar
    def carregar(self, nota):
        self.carregando = True
        self.document().clear()
        if nota:
            self.document().setHtml(nota['html'] or H.escape(nota['texto'] or '').replace('\n', '<br>'))
            self.aplicar_marcas(nota.get('marcas'))
        self.document().setModified(False)
        self.document().clearUndoRedoStacks()
        self.carregando = False

    def comecar_com_titulo(self):
        """Nota nova começa no estilo Título, como no Mac."""
        self.carregando = True
        self._aplicar_estilo_bloco(self.textCursor(), 'titulo')
        self.carregando = False


# ---------------------------------------------------------------- listas (barra lateral e notas)

class DelegadoPastas(QStyledItemDelegate):
    def sizeHint(self, op, idx):
        return QSize(200, 26 if idx.data(Qt.UserRole + 1) == 'titulo' else 30)

    def paint(self, p, op, idx):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        c = cores()
        r = QRectF(op.rect)
        tipo = idx.data(Qt.UserRole + 1)
        if tipo == 'titulo':
            p.setPen(c['sub'])
            p.setFont(fonte(11, QFont.Bold))
            p.drawText(r.adjusted(14, 4, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, idx.data(Qt.DisplayRole))
            p.restore()
            return
        if op.state & QStyle.State_Selected:
            p.setPen(Qt.NoPen)
            p.setBrush(c['sel'])
            p.drawRoundedRect(r.adjusted(8, 1, -8, -1), 6, 6)
        ic = {APAGADAS: 'lixo', PASTA_RAPIDAS: 'rapida'}.get(idx.data(Qt.UserRole), 'pasta')
        glifo(p, ic, QRectF(r.x() + 18, r.y() + 6, 18, 18), AMARELO)
        p.setPen(c['texto'])
        p.setFont(fonte(13))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(r.x() + 44, r.y(), r.width() - 90, r.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(idx.data(Qt.DisplayRole), Qt.ElideRight, int(r.width() - 90)))
        p.setPen(c['sub'])
        p.drawText(r.adjusted(0, 0, -18, 0), Qt.AlignRight | Qt.AlignVCenter, str(idx.data(Qt.UserRole + 2) or ''))
        p.restore()


class ListaPastas(QListWidget):
    """Barra lateral; aceita notas arrastadas da lista."""
    soltou = pyqtSignal(str, str)          # nota, pasta

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setItemDelegate(DelegadoPastas())
        self.setFrameShape(QFrame.NoFrame)

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasFormat('application/x-pomar-nota') else e.ignore()

    def dragMoveEvent(self, e):
        it = self.itemAt(e.pos())
        if it and it.data(Qt.UserRole + 1) == 'pasta' and it.data(Qt.UserRole) != APAGADAS \
                and e.mimeData().hasFormat('application/x-pomar-nota'):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        it = self.itemAt(e.pos())
        if it and e.mimeData().hasFormat('application/x-pomar-nota'):
            self.soltou.emit(bytes(e.mimeData().data('application/x-pomar-nota')).decode(), it.data(Qt.UserRole))
            e.acceptProposedAction()


class DelegadoNotas(QStyledItemDelegate):
    def __init__(self, janela):
        super().__init__()
        self.j = janela

    def sizeHint(self, op, idx):
        if self.j.galeria:
            return QSize(176, 206)
        return QSize(200, 30 if idx.data(Qt.UserRole + 1) == 'titulo' else 66)

    def paint(self, p, op, idx):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        c = cores()
        r = QRectF(op.rect)
        tipo = idx.data(Qt.UserRole + 1)
        if tipo == 'titulo':
            p.setPen(c['texto'])
            p.setFont(fonte(13, QFont.Bold))
            p.drawText(r.adjusted(18, 6, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, idx.data(Qt.DisplayRole))
            p.restore()
            return
        n = self.j.cache.get(idx.data(Qt.UserRole))
        if not n:
            p.restore()
            return
        sel = bool(op.state & QStyle.State_Selected)
        foco = self.j.lista.hasFocus()
        img = primeira_imagem(n['html'])
        if self.j.galeria:
            self._cartao(p, r, n, sel, foco, img, c)
            p.restore()
            return
        if sel:
            p.setPen(Qt.NoPen)
            p.setBrush(c['selfoco'] if foco else c['sel'])
            p.drawRoundedRect(r.adjusted(8, 1, -8, -1), 7, 7)
        else:
            prox = self.j.lista.item(idx.row() + 1)
            if prox and prox.data(Qt.UserRole + 1) == 'nota' and not prox.isSelected():
                p.setPen(QPen(c['linha'], 1))
                p.drawLine(QPointF(r.x() + 20, r.bottom()), QPointF(r.right() - 12, r.bottom()))
        dir_ = r.right() - (62 if img else 16)
        x0 = r.x() + 20
        p.setPen(c['texto'])
        p.setFont(fonte(13, QFont.Bold))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(x0, r.y() + 9, dir_ - x0, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(n['titulo'] or 'Nova Nota', Qt.ElideRight, int(dir_ - x0)))
        p.setFont(fonte(12, QFont.DemiBold))
        d = data_curta(n['editada'])
        p.setPen(c['texto'])
        fm2 = QFontMetrics(p.font())
        p.drawText(QRectF(x0, r.y() + 29, dir_ - x0, 18), Qt.AlignLeft | Qt.AlignVCenter, d)
        dw = fm2.horizontalAdvance(d) + 8
        p.setFont(fonte(12))
        p.setPen(c['sub'])
        prev = previa_de(n['texto']) or 'Nenhum texto adicional'
        p.drawText(QRectF(x0 + dw, r.y() + 29, dir_ - x0 - dw, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetrics(p.font()).elidedText(prev, Qt.ElideRight, int(dir_ - x0 - dw)))
        if self.j.pasta_atual is None or self.j.busca.text():
            pasta = self.j.banco.pasta(n['pasta'])
            glifo(p, 'pasta', QRectF(x0, r.y() + 48, 12, 12), c['sub'])
            p.setFont(fonte(11))
            p.drawText(QRectF(x0 + 16, r.y() + 46, dir_ - x0, 16), Qt.AlignLeft | Qt.AlignVCenter,
                       pasta['nome'] if pasta else '')
        if n['fixada']:
            glifo(p, 'alfinete', QRectF(r.x() + 6, r.y() + 12, 11, 11), AMARELO)
        if img:
            pm = self.j.miniatura(img, 44)
            if pm:
                rr = QRectF(r.right() - 58, r.y() + 11, 44, 44)
                cam = QPainterPath()
                cam.addRoundedRect(rr, 6, 6)
                p.setClipPath(cam)
                p.drawPixmap(rr.toRect(), pm)
        p.restore()

    def _cartao(self, p, r, n, sel, foco, img, c):
        card = QRectF(r.x() + 10, r.y() + 8, r.width() - 20, 142)
        p.setPen(QPen(AMARELO if sel else c['linha'], 3 if sel else 1))
        p.setBrush(c['papel'])
        p.drawRoundedRect(card, 10, 10)
        dentro = card.adjusted(8, 8, -8, -8)
        pm = self.j.miniatura(img, 160) if img else None
        if pm:
            cam = QPainterPath()
            cam.addRoundedRect(card.adjusted(1.5, 1.5, -1.5, -1.5), 9, 9)
            p.save()
            p.setClipPath(cam)
            esc = pm.size().scaled(card.size().toSize(), Qt.KeepAspectRatioByExpanding)
            alvo = QRectF(card.center().x() - esc.width() / 2, card.center().y() - esc.height() / 2, esc.width(),
                          esc.height())
            p.drawPixmap(alvo.toRect(), pm)
            p.restore()
        else:
            p.setPen(c['texto'])
            p.setFont(fonte(10, QFont.Bold))
            p.drawText(QRectF(dentro.x(), dentro.y(), dentro.width(), 14), Qt.AlignLeft,
                       QFontMetrics(p.font()).elidedText(n['titulo'] or 'Nova Nota', Qt.ElideRight,
                                                         int(dentro.width())))
            p.setFont(fonte(9))
            p.setPen(c['sub'])
            corpo = '\n'.join((n['texto'] or '').replace('\ufffc', '').strip().split('\n')[1:12])
            p.drawText(dentro.adjusted(0, 18, 0, 0), Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, corpo)
        p.setPen(c['texto'])
        p.setFont(fonte(12, QFont.Bold))
        p.drawText(QRectF(r.x() + 6, card.bottom() + 6, r.width() - 12, 18), Qt.AlignCenter,
                   QFontMetrics(p.font()).elidedText(n['titulo'] or 'Nova Nota', Qt.ElideRight, int(r.width() - 12)))
        p.setPen(c['sub'])
        p.setFont(fonte(11))
        p.drawText(QRectF(r.x() + 6, card.bottom() + 24, r.width() - 12, 16), Qt.AlignCenter,
                   data_curta(n['editada']))


class ListaNotas(QListWidget):
    """Lista do meio: arrasta notas (para as pastas)."""

    def __init__(self):
        super().__init__()
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)

    def mimeData(self, itens):
        m = QMimeData()
        if itens and itens[0].data(Qt.UserRole + 1) == 'nota':
            m.setData('application/x-pomar-nota', itens[0].data(Qt.UserRole).encode())
        return m

    def mimeTypes(self):
        return ['application/x-pomar-nota']

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.viewport().update()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.viewport().update()


# ---------------------------------------------------------------- barras

class Botao(QToolButton):
    def __init__(self, nome, dica, f=None):
        super().__init__()
        self.nome = nome
        self.setToolTip(dica)
        self.setAutoRaise(True)
        self.setIconSize(QSize(18, 18))
        self.setFixedSize(34, 30)
        if f:
            self.clicked.connect(f)
        self.pintar()

    def pintar(self):
        self.setIcon(simbolo(self.nome, cores()['sub'], 18))


class BarraBusca(QFrame):
    """⌘F: buscar dentro da nota."""

    def __init__(self, editor):
        super().__init__()
        self.ed = editor
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 6, 12, 6)
        self.campo = QLineEdit()
        self.campo.setPlaceholderText('Buscar na nota')
        self.campo.setClearButtonEnabled(True)
        self.campo.textChanged.connect(self._buscar)
        self.campo.returnPressed.connect(lambda: self.passo(1))
        h.addWidget(self.campo, 1)
        self.conta = QLabel('')
        h.addWidget(self.conta)
        for t, d in (('‹', -1), ('›', 1)):
            b = QPushButton(t)
            b.setFixedWidth(28)
            b.clicked.connect(lambda _, d=d: self.passo(d))
            h.addWidget(b)
        ok = QPushButton('OK')
        ok.clicked.connect(self.fechar)
        h.addWidget(ok)
        self.i = -1
        self.hide()

    def abrir(self):
        self.show()
        c = self.ed.textCursor()
        if c.hasSelection():
            self.campo.setText(c.selectedText())
        self.campo.setFocus()
        self.campo.selectAll()
        self._buscar(self.campo.text())

    def _buscar(self, t):
        n = self.ed.destacar(t)
        self.conta.setText(f'{n} encontrada{"s" if n != 1 else ""}' if t else '')
        self.i = -1
        if n:
            self.passo(1)

    def passo(self, d):
        s = self.ed.buscas
        if not s:
            return
        self.i = (self.i + d) % len(s)
        self.ed.setTextCursor(s[self.i].cursor)
        self.ed.ensureCursorVisible()

    def fechar(self):
        self.ed.destacar('')
        self.hide()
        self.ed.setFocus()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.fechar()
        else:
            super().keyPressEvent(e)


class DialogoLink(QDialog):
    def __init__(self, pai, texto='', url=''):
        super().__init__(pai)
        self.setWindowTitle('Adicionar Link')
        f = QFormLayout(self)
        self.texto = QLineEdit(texto)
        self.url = QLineEdit(url)
        self.url.setPlaceholderText('https://')
        f.addRow('Texto', self.texto)
        f.addRow('Link para', self.url)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText('OK')
        bb.button(QDialogButtonBox.Cancel).setText('Cancelar')
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self.setMinimumWidth(380)


# ---------------------------------------------------------------- exportar / importar

def html_para_fora(html, anexos):
    """Troca 'anexo:' pelo caminho do arquivo (para PDF, Markdown e impressão)."""
    return (html or '').replace('src="anexo:', 'src="file://' + anexos.rstrip('/') + '/')


def documento_para_fora(nota, banco):
    d = QTextDocument()
    d.setDefaultFont(fonte(TAM_CORPO))
    d.setHtml(html_para_fora(nota['html'], banco.anexos))
    for n, v in nota.get('marcas') or []:
        b = d.findBlockByNumber(int(n))
        if b.isValid() and b.textList():
            bf = b.blockFormat()
            bf.setMarker(QTextBlockFormat.MarkerType.Checked if v == 2 else QTextBlockFormat.MarkerType.Unchecked)
            QTextCursor(b).setBlockFormat(bf)
    return d


def exportar(nota, banco, caminho):
    """Pela extensão: .pdf, .md ou .txt (texto puro)."""
    ext = os.path.splitext(caminho)[1].lower()
    d = documento_para_fora(nota, banco)
    if ext == '.pdf':
        from PyQt5.QtPrintSupport import QPrinter
        pr = QPrinter(QPrinter.HighResolution)
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setOutputFileName(caminho)
        pr.setDocName(nota['titulo'] or 'Nota')
        d.print_(pr)
        return True
    texto = d.toMarkdown() if ext == '.md' else d.toPlainText().replace('\ufffc', '')
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(texto)
    os.replace(tmp, caminho)
    return True


def importar(caminho, banco, pasta=PASTA_NOTAS):
    """.txt, .md, .markdown, .html/.htm → nota nova. Devolve o id."""
    with open(caminho, encoding='utf-8', errors='replace') as f:
        bruto = f.read()
    ext = os.path.splitext(caminho)[1].lower()
    ed = Editor(banco)
    ed.carregando = True
    if ext in ('.md', '.markdown'):
        ed.document().setMarkdown(bruto)
    elif ext in ('.html', '.htm'):
        ed.document().setHtml(bruto)
    else:
        ed.document().setPlainText(bruto)
    texto = ed.toPlainText()
    ident = banco.nova_nota(pasta, ed.toHtml(), texto, ed.marcas())
    try:
        t = os.path.getmtime(caminho)
        with banco.db:
            banco.db.execute('UPDATE notas SET criada=?, editada=? WHERE id=?', (t, t, ident))
    except OSError:
        pass
    return ident


# ---------------------------------------------------------------- a janela

class Janela(QMainWindow):
    def __init__(self, banco=None):
        super().__init__()
        self.banco = banco or Banco()
        self.cfg = ler_cfg()
        self.banco.expirar()
        self.cache = {}
        self.minis = {}
        self.pasta_atual = PASTA_NOTAS
        self.atual = None
        self.galeria = bool(self.cfg.get('galeria'))
        self.ordem = self.cfg.get('ordem', 'editada')
        self._construindo = False
        self.setWindowTitle(APP_NOME)
        self.resize(*self.cfg.get('tamanho', [1060, 680]))
        self._montar()
        self._menus()
        self._aparencia()
        self.salvar_timer = QTimer(self, singleShot=True, interval=600)
        self.salvar_timer.timeout.connect(self.salvar)
        self.versao = self.banco.versao()
        self.vigia_banco = QTimer(self, interval=2500)
        self.vigia_banco.timeout.connect(self._vigiar_banco)
        self.vigia_banco.start()
        self.vigia = QFileSystemWatcher(self)
        if os.path.exists(APARENCIA):
            self.vigia.addPath(APARENCIA)
        self.vigia.fileChanged.connect(lambda *_: (QTimer.singleShot(150, self._aparencia),
                                                    os.path.exists(APARENCIA) and self.vigia.addPath(APARENCIA)))
        self.encher_pastas()
        self.escolher_pasta(PASTA_NOTAS)

    # ---------- montagem
    def _montar(self):
        raiz = QWidget()
        v = QVBoxLayout(raiz)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.barra = QWidget()
        self.barra.setObjectName('barra')
        self.barra.setAttribute(Qt.WA_StyledBackground, True)
        self.barra.setFixedHeight(48)
        hb = QHBoxLayout(self.barra)
        hb.setContentsMargins(10, 6, 12, 6)
        hb.setSpacing(2)
        self.b_lateral = Botao('lateral', 'Mostrar/Ocultar Pastas (⌥⌘S)', self.alternar_pastas)
        hb.addWidget(self.b_lateral)
        hb.addSpacing(160)
        self.b_lista = Botao('vislista', 'Lista (⌘1)', lambda: self.ver_galeria(False))
        self.b_galeria = Botao('galeria', 'Galeria (⌘2)', lambda: self.ver_galeria(True))
        self.b_apagar = Botao('lixo', 'Apagar', self.apagar_nota)
        for b in (self.b_lista, self.b_galeria, self.b_apagar):
            hb.addWidget(b)
        hb.addSpacing(120)
        self.b_nova = Botao('escrever', 'Nova Nota (⌘N)', self.nova_nota)
        hb.addWidget(self.b_nova)
        self.b_estilo = Botao('Aa', 'Estilos de Parágrafo')
        self.b_estilo.setPopupMode(QToolButton.InstantPopup)
        hb.addWidget(self.b_estilo)
        self.b_check = Botao('checklist', 'Checklist (⇧⌘L)', lambda: self.ed.estilo('checklist'))
        self.b_tabela = Botao('tabela', 'Tabela (⌥⌘T)', lambda: self.ed.inserir_tabela())
        self.b_imagem = Botao('imagem', 'Inserir Imagem…', self.escolher_imagem)
        self.b_link = Botao('link', 'Adicionar Link (⌘K)', self.pedir_link)
        for b in (self.b_check, self.b_tabela, self.b_imagem, self.b_link):
            hb.addWidget(b)
        hb.addStretch(1)
        self.b_compartilhar = Botao('compartilhar', 'Compartilhar e Exportar')
        self.b_compartilhar.setPopupMode(QToolButton.InstantPopup)
        hb.addWidget(self.b_compartilhar)
        hb.addSpacing(6)
        self.busca = QLineEdit()
        self.busca.setObjectName('busca')
        self.busca.setPlaceholderText('Buscar')
        self.busca.setClearButtonEnabled(True)
        self.busca.setFixedWidth(200)
        self.busca.textChanged.connect(lambda *_: self.encher_notas())
        hb.addWidget(self.busca)
        v.addWidget(self.barra)
        self.sp = QSplitter(Qt.Horizontal)
        self.sp.setHandleWidth(1)
        self.sp.setChildrenCollapsible(False)
        lat = QWidget()
        lat.setObjectName('lateral')
        lat.setAttribute(Qt.WA_StyledBackground, True)
        vl = QVBoxLayout(lat)
        vl.setContentsMargins(0, 6, 0, 8)
        self.pastas = ListaPastas()
        self.pastas.setObjectName('pastas')
        self.pastas.currentItemChanged.connect(self._pasta_mudou)
        self.pastas.soltou.connect(self.mover_nota)
        self.pastas.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pastas.customContextMenuRequested.connect(self._menu_pasta)
        vl.addWidget(self.pastas, 1)
        bn = QPushButton('  Nova Pasta')
        bn.setObjectName('novapasta')
        bn.setIcon(QIcon(simbolo('pasta', cores()['sub'], 16)))
        bn.setFlat(True)
        bn.clicked.connect(self.nova_pasta)
        self.b_nova_pasta = bn
        vl.addWidget(bn, 0, Qt.AlignLeft)
        self.sp.addWidget(lat)
        self.lateral = lat
        self.lista = ListaNotas()
        self.lista.setObjectName('notas')
        self.delegado = DelegadoNotas(self)
        self.lista.setItemDelegate(self.delegado)
        self.lista.currentItemChanged.connect(self._nota_mudou)
        self.lista.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self._menu_nota)
        self.sp.addWidget(self.lista)
        dir_ = QWidget()
        dir_.setObjectName('direita')
        dir_.setAttribute(Qt.WA_StyledBackground, True)
        vd = QVBoxLayout(dir_)
        vd.setContentsMargins(0, 0, 0, 0)
        vd.setSpacing(0)
        self.aviso = QWidget()
        ha = QHBoxLayout(self.aviso)
        ha.setContentsMargins(16, 8, 16, 8)
        self.aviso_txt = QLabel('Notas apagadas não podem ser editadas.')
        ha.addWidget(self.aviso_txt, 1)
        rec = QPushButton('Recuperar')
        rec.clicked.connect(self.recuperar_nota)
        ha.addWidget(rec)
        self.aviso.hide()
        vd.addWidget(self.aviso)
        self.data = QLabel('')
        self.data.setAlignment(Qt.AlignCenter)
        self.data.setFont(fonte(11))
        self.data.setContentsMargins(0, 10, 0, 0)
        vd.addWidget(self.data)
        self.ed = Editor(self.banco)
        self.ed.alterado.connect(self._editou)
        self.barra_busca = BarraBusca(self.ed)
        vd.addWidget(self.barra_busca)
        vd.addWidget(self.ed, 1)
        self.vazio = QLabel('Nenhuma Nota')
        self.vazio.setAlignment(Qt.AlignCenter)
        self.vazio.setFont(fonte(16))
        vd.addWidget(self.vazio, 1)
        self.vazio.hide()
        self.sp.addWidget(dir_)
        self.direita = dir_
        lat.setMinimumWidth(170)
        self.lista.setMinimumWidth(240)
        for l in (self.pastas, self.lista):
            l.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sp.setSizes(self.cfg.get('divisoes', [210, 300, 560]))
        self.sp.setStretchFactor(2, 1)
        v.addWidget(self.sp, 1)
        self.setCentralWidget(raiz)
        self.lateral.setVisible(self.cfg.get('pastas', True))
        self._aplicar_vista()

    def _menu_estilos(self):
        m = QMenu(self)
        for k, rot, px, peso, _ in ESTILOS:
            a = m.addAction(rot, lambda k=k: self.ed.estilo(k))
            f = fonte(min(px, 20), peso)
            if k == 'mono':
                f.setFamily(familia_mono())
            a.setFont(f)
            a.setCheckable(True)
            a.setData(k)
        m.addSeparator()
        for k, rot in (('marcadores', '•  Lista com Marcadores'), ('tracejada', '–  Lista Tracejada'),
                       ('numerada', '1.  Lista Numerada')):
            a = m.addAction(rot, lambda k=k: self.ed.estilo(k))
            a.setCheckable(True)
            a.setData(k)
        m.aboutToShow.connect(lambda: [a.setChecked(a.data() == self.ed.estilo_atual()) for a in m.actions()])
        return m

    def _menu_compartilhar(self):
        m = QMenu(self)
        m.addAction('Exportar como PDF…', lambda: self.exportar_nota('.pdf'))
        m.addAction('Exportar como Texto (.txt)…', lambda: self.exportar_nota('.txt'))
        m.addAction('Exportar como Markdown (.md)…', lambda: self.exportar_nota('.md'))
        m.addSeparator()
        m.addAction('Copiar Nota', self.copiar_nota)
        m.addAction('Imprimir…', self.imprimir)
        return m

    def _menus(self):
        self.b_estilo.setMenu(self._menu_estilos())
        self.b_compartilhar.setMenu(self._menu_compartilhar())
        b = self.menuBar()
        self.acoes = {}

        def acao(m, nome, tecla, f, chave=None, marcavel=False):
            a = QAction(nome, self)
            if tecla:
                a.setShortcut(QKeySequence(tecla))
            a.setCheckable(marcavel)
            a.triggered.connect(f)
            m.addAction(a)
            if chave:
                self.acoes[chave] = a
            return a
        m = b.addMenu('Arquivo')
        acao(m, 'Nova Nota', 'Ctrl+N', self.nova_nota)
        acao(m, 'Nova Pasta', 'Ctrl+Shift+N', self.nova_pasta)
        acao(m, 'Nova Nota Rápida', None, lambda: abrir_rapida(self.banco, self))
        m.addSeparator()
        acao(m, 'Fechar', 'Ctrl+W', self.close)
        m.addSeparator()
        acao(m, 'Importar para Notas…', None, self.importar_arquivos)
        ex = m.addMenu('Exportar')
        ex.addAction('Como PDF…', lambda: self.exportar_nota('.pdf'))
        ex.addAction('Como Texto (.txt)…', lambda: self.exportar_nota('.txt'))
        ex.addAction('Como Markdown (.md)…', lambda: self.exportar_nota('.md'))
        m.addSeparator()
        acao(m, 'Fixar Nota', None, self.fixar_nota, 'fixar')
        acao(m, 'Duplicar Nota', 'Ctrl+D', self.duplicar_nota)
        m.addSeparator()
        acao(m, 'Imprimir…', 'Ctrl+P', self.imprimir)
        m = b.addMenu('Editar')
        acao(m, 'Desfazer', 'Ctrl+Z', lambda: self.ed.undo())
        acao(m, 'Refazer', 'Ctrl+Shift+Z', lambda: self.ed.redo())
        m.addSeparator()
        acao(m, 'Adicionar Link…', 'Ctrl+K', self.pedir_link)
        acao(m, 'Inserir Imagem…', None, self.escolher_imagem)
        m.addSeparator()
        a = acao(m, 'Apagar Nota', 'Ctrl+Backspace', self.apagar_nota)
        a.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        self.lista.addAction(a)
        m.addSeparator()
        acao(m, 'Buscar na Nota', 'Ctrl+F', lambda: self.barra_busca.abrir())
        acao(m, 'Buscar em Todas as Notas', 'Ctrl+Alt+F', lambda: (self.busca.setFocus(), self.busca.selectAll()))
        m = b.addMenu('Formatar')
        for k, rot, _, _, _ in ESTILOS:
            tecla = {'titulo': 'Ctrl+Shift+T', 'cabecalho': 'Ctrl+Shift+H', 'subcabecalho': 'Ctrl+Shift+J',
                     'corpo': 'Ctrl+Shift+B', 'mono': 'Ctrl+Shift+M'}[k]
            acao(m, rot, tecla, lambda _, k=k: self.ed.estilo(k))
        m.addSeparator()
        acao(m, 'Lista com Marcadores', 'Ctrl+Shift+7', lambda: self.ed.estilo('marcadores'))
        acao(m, 'Lista Tracejada', 'Ctrl+Shift+8', lambda: self.ed.estilo('tracejada'))
        acao(m, 'Lista Numerada', 'Ctrl+Shift+9', lambda: self.ed.estilo('numerada'))
        m.addSeparator()
        acao(m, 'Checklist', 'Ctrl+Shift+L', lambda: self.ed.estilo('checklist'))
        acao(m, 'Marcar como Concluído', 'Ctrl+Shift+U', lambda: self.ed.marcar_item())
        mais = m.addMenu('Mais')
        mais.addAction('Marcar Tudo', lambda: self.ed.marcar_todos(True))
        mais.addAction('Desmarcar Tudo', lambda: self.ed.marcar_todos(False))
        mais.addAction('Mover Itens Marcados para o Fim', lambda: self.ed.mover_marcados_para_o_fim())
        mais.addAction('Apagar Itens Marcados', lambda: self.ed.apagar_marcados())
        m.addSeparator()
        acao(m, 'Tabela', 'Ctrl+Alt+T', lambda: self.ed.inserir_tabela())
        m.addSeparator()
        fo = m.addMenu('Fonte')
        acao(fo, 'Negrito', 'Ctrl+B', lambda: self._fmt('negrito'))
        acao(fo, 'Itálico', 'Ctrl+I', lambda: self._fmt('italico'))
        acao(fo, 'Sublinhado', 'Ctrl+U', lambda: self._fmt('sublinhado'))
        acao(fo, 'Tachado', None, lambda: self._fmt('tachado'))
        de = m.addMenu('Destaque')
        for nome, cor in DESTAQUES:
            px = QPixmap(14, 14)
            px.fill(Qt.transparent)
            pp = QPainter(px)
            pp.setRenderHint(QPainter.Antialiasing)
            pp.setPen(Qt.NoPen)
            pp.setBrush(QColor(cor))
            pp.drawEllipse(1, 1, 12, 12)
            pp.end()
            de.addAction(QIcon(px), nome, lambda cor=cor: self.destacar(cor))
        de.addSeparator()
        de.addAction('Remover Destaque', lambda: self.destacar(None))
        m.addSeparator()
        acao(m, 'Aumentar Recuo', 'Ctrl+]', lambda: self.ed.recuar(1))
        acao(m, 'Diminuir Recuo', 'Ctrl+[', lambda: self.ed.recuar(-1))
        m = b.addMenu('Visualizar')
        self.a_lista = acao(m, 'como Lista', 'Ctrl+1', lambda: self.ver_galeria(False), marcavel=True)
        self.a_galeria = acao(m, 'como Galeria', 'Ctrl+2', lambda: self.ver_galeria(True), marcavel=True)
        m.addSeparator()
        o = m.addMenu('Ordenar Por')
        self.a_ordem = {}
        for k, n in (('editada', 'Data de Edição'), ('criada', 'Data de Criação'), ('titulo', 'Título')):
            self.a_ordem[k] = acao(o, n, None, lambda _, k=k: self.ordenar(k), marcavel=True)
        m.addSeparator()
        acao(m, 'Mostrar/Ocultar Pastas', 'Ctrl+Alt+S', self.alternar_pastas)
        self._marcar_vista()

    def _aparencia(self):
        QApplication.instance().setPalette(paleta())
        c = cores()
        self.setStyleSheet(f"""
            QMainWindow {{ background: {css(c['fundo'])}; }}
            QWidget#barra {{ background: {css(c['barra'])}; border-bottom: 1px solid {css(c['linha'])}; }}
            QWidget#lateral, QListWidget#pastas {{ background: {css(c['lateral'])}; }}
            QListWidget#pastas {{ border: none; outline: none; }}
            QListWidget#notas {{ background: {css(c['lista'])}; border: none; outline: none; }}
            QWidget#direita {{ background: {css(c['papel'])}; }}
            QTextEdit {{ background: {css(c['papel'])}; color: {css(c['texto'])};
                selection-background-color: {css(QColor('#6b5a24') if tema_escuro() else QColor('#fbe7a1'))}; }}
            QLineEdit#busca {{ background: {css(c['campo'])}; border: none; border-radius: 7px; padding: 4px 8px;
                color: {css(c['texto'])}; font-size: 13px; }}
            QPushButton#novapasta {{ color: {css(c['sub'])}; border: none; padding: 4px 12px; font-size: 13px;
                text-align: left; }}
            QToolButton {{ border: none; border-radius: 6px; }}
            QToolButton:hover {{ background: {css(c['campo'])}; }}
            QToolButton::menu-indicator {{ image: none; width: 0; }}
            QSplitter::handle {{ background: {css(c['linha'])}; }}
        """)
        self.data.setStyleSheet(f'color: {css(c["sub"])};')
        self.vazio.setStyleSheet(f'color: {css(c["sub"])};')
        self.aviso.setStyleSheet(f'background: {css(c["lista"])}; color: {css(c["sub"])};')
        for b in self.barra.findChildren(Botao):
            b.pintar()
        self.b_nova_pasta.setIcon(QIcon(simbolo('pasta', c['sub'], 16)))
        self.ed.viewport().update()
        self.lista.viewport().update()

    # ---------- pastas
    def encher_pastas(self):
        atual = self.pasta_atual
        self.pastas.blockSignals(True)
        self.pastas.clear()
        t = QListWidgetItem('No Meu ' + nome_computador())
        t.setData(Qt.UserRole + 1, 'titulo')
        t.setFlags(Qt.NoItemFlags)
        self.pastas.addItem(t)
        for x in self.banco.pastas():
            it = QListWidgetItem(x['nome'])
            it.setData(Qt.UserRole, x['id'])
            it.setData(Qt.UserRole + 1, 'pasta')
            it.setData(Qt.UserRole + 2, x['conta'])
            self.pastas.addItem(it)
        n = self.banco.conta_apagadas()
        if n:
            it = QListWidgetItem('Apagadas Recentemente')
            it.setData(Qt.UserRole, APAGADAS)
            it.setData(Qt.UserRole + 1, 'pasta')
            it.setData(Qt.UserRole + 2, n)
            self.pastas.addItem(it)
        for i in range(self.pastas.count()):
            if self.pastas.item(i).data(Qt.UserRole) == atual:
                self.pastas.setCurrentRow(i)
        self.pastas.blockSignals(False)

    def escolher_pasta(self, ident):
        for i in range(self.pastas.count()):
            if self.pastas.item(i).data(Qt.UserRole) == ident:
                self.pastas.setCurrentRow(i)
                self._pasta_mudou(self.pastas.item(i), None)
                return

    def _pasta_mudou(self, it, _ant=None):
        if it is None or it.data(Qt.UserRole + 1) != 'pasta':
            return
        self.salvar()
        self.pasta_atual = it.data(Qt.UserRole)
        if self.busca.text():
            self.busca.blockSignals(True)
            self.busca.clear()
            self.busca.blockSignals(False)
        self.atual = None
        self.encher_notas()

    def nova_pasta(self, nome=None):
        if nome is None:
            nome, ok = QInputDialog.getText(self, 'Nova Pasta', 'Nome:', text='Nova Pasta')
            if not ok:
                return
        ident = self.banco.nova_pasta(nome)
        self.pasta_atual = ident
        self.encher_pastas()
        self.escolher_pasta(ident)
        return ident

    def _menu_pasta(self, pos):
        it = self.pastas.itemAt(pos)
        if not it or it.data(Qt.UserRole + 1) != 'pasta':
            return
        ident = it.data(Qt.UserRole)
        m = QMenu(self)
        if ident == APAGADAS:
            m.addAction('Apagar Tudo de Vez…', self.esvaziar_apagadas)
        elif ident != PASTA_NOTAS:
            m.addAction('Renomear Pasta', lambda: self.renomear_pasta(ident))
            m.addAction('Apagar Pasta', lambda: self.apagar_pasta(ident))
        m.addAction('Nova Pasta', self.nova_pasta)
        m.popup(self.pastas.mapToGlobal(pos))

    def renomear_pasta(self, ident, nome=None):
        if nome is None:
            nome, ok = QInputDialog.getText(self, 'Renomear Pasta', 'Nome:', text=self.banco.pasta(ident)['nome'])
            if not ok:
                return
        self.banco.renomear_pasta(ident, nome)
        self.encher_pastas()

    def apagar_pasta(self, ident, confirmar=True):
        if confirmar:
            r = QMessageBox.question(self, 'Apagar Pasta', 'Apagar a pasta? As notas dela vão para Apagadas '
                                     'Recentemente.', QMessageBox.Yes | QMessageBox.Cancel)
            if r != QMessageBox.Yes:
                return
        if self.banco.apagar_pasta(ident):
            self.pasta_atual = PASTA_NOTAS
            self.encher_pastas()
            self.escolher_pasta(PASTA_NOTAS)

    def esvaziar_apagadas(self, confirmar=True):
        if confirmar and QMessageBox.question(self, 'Apagadas Recentemente', 'Apagar de vez todas as notas desta '
                                              'pasta?', QMessageBox.Yes | QMessageBox.Cancel) != QMessageBox.Yes:
            return
        self.banco.esvaziar_apagadas()
        self.pasta_atual = PASTA_NOTAS
        self.encher_pastas()
        self.escolher_pasta(PASTA_NOTAS)

    # ---------- notas
    def encher_notas(self, manter=True):
        busca = self.busca.text().strip()
        pasta = None if busca else self.pasta_atual
        notas = self.banco.notas(pasta, busca, self.ordem)
        self.cache = {n['id']: n for n in notas}
        alvo = self.atual if manter else None
        self._construindo = True
        self.lista.clear()

        def titulo(t):
            if self.galeria:
                return
            it = QListWidgetItem(t)
            it.setData(Qt.UserRole + 1, 'titulo')
            it.setFlags(Qt.NoItemFlags)
            self.lista.addItem(it)
        grupo = None
        if busca and notas:
            titulo(f'{len(notas)} resultado{"s" if len(notas) != 1 else ""}')
        for n in notas:
            if not busca:
                if n['fixada']:
                    g = 'Fixadas'
                elif self.ordem == 'titulo' or self.pasta_atual == APAGADAS:
                    g = 'Notas' if any(x['fixada'] for x in notas) else None
                else:
                    g = grupo_data(n['criada'] if self.ordem == 'criada' else n['editada'])
                if g != grupo and g:
                    titulo(g)
                grupo = g
            it = QListWidgetItem(n['titulo'] or 'Nova Nota')
            it.setData(Qt.UserRole, n['id'])
            it.setData(Qt.UserRole + 1, 'nota')
            self.lista.addItem(it)
        self._construindo = False
        linha = next((i for i in range(self.lista.count()) if alvo and self.lista.item(i).data(Qt.UserRole) == alvo),
                     None)
        if linha is None:
            linha = next((i for i in range(self.lista.count())
                          if self.lista.item(i).data(Qt.UserRole + 1) == 'nota'), None)
        if linha is not None:
            self.lista.setCurrentRow(linha)
            if self.lista.item(linha).data(Qt.UserRole) != self.atual:
                self.abrir_nota(self.lista.item(linha).data(Qt.UserRole))
        else:
            self.abrir_nota(None)

    def _nota_mudou(self, it, _ant=None):
        if self._construindo or it is None or it.data(Qt.UserRole + 1) != 'nota':
            return
        ident = it.data(Qt.UserRole)
        if ident != self.atual:
            anterior = self.atual
            self.salvar()
            self._descartar_vazia(anterior, ident)
            self.abrir_nota(ident)

    def _descartar_vazia(self, anterior, nova):
        """Nota nova deixada em branco some (como no Mac)."""
        if anterior and anterior != nova:
            n = self.banco.nota(anterior)
            if n and not n['apagada'] and not (n['texto'] or '').strip() and 'anexo:' not in (n['html'] or ''):
                self.banco.destruir(anterior)
                QTimer.singleShot(0, lambda: (self.encher_pastas(), self.encher_notas()))

    def abrir_nota(self, ident):
        self.atual = ident
        n = self.banco.nota(ident) if ident else None
        self.ed.setVisible(n is not None)
        self.data.setVisible(n is not None)
        self.vazio.setVisible(n is None)
        self.barra_busca.fechar() if self.barra_busca.isVisible() else None
        self.ed.carregar(n)
        apagada = bool(n and n['apagada'])
        self.ed.setReadOnly(apagada)
        self.aviso.setVisible(apagada)
        if n:
            self.data.setText(data_longa(n['editada']))
            if not (n['texto'] or '').strip() and not apagada:
                self.ed.comecar_com_titulo()
        if 'fixar' in self.acoes:
            self.acoes['fixar'].setText('Desafixar Nota' if n and n['fixada'] else 'Fixar Nota')

    def _editou(self):
        if self.atual:
            self.salvar_timer.start()

    def salvar(self):
        """Grava a nota aberta (chamado 0,6 s depois de digitar, ao trocar de nota e ao fechar)."""
        self.salvar_timer.stop()
        if not self.atual or not self.ed.document().isModified() or self.ed.isReadOnly():
            return
        texto = self.ed.toPlainText()
        self.banco.gravar(self.atual, self.ed.toHtml(), texto, self.ed.marcas())
        self.ed.document().setModified(False)
        self.versao = self.banco.versao()
        n = self.banco.nota(self.atual)
        if n:
            self.cache[self.atual] = n
            self.data.setText(data_longa(n['editada']))
        primeira = next((i for i in range(self.lista.count()) if self.lista.item(i).data(Qt.UserRole + 1) == 'nota'),
                        None)
        atual_linha = self.lista.currentRow()
        if self.ordem == 'editada' and primeira is not None and atual_linha != primeira and n and not n['fixada']:
            self.encher_notas()                     # a nota editada sobe para o topo
        else:
            self.lista.viewport().update()
        self._contar_pastas()

    def _contar_pastas(self):
        contas = {x['id']: x['conta'] for x in self.banco.pastas()}
        for i in range(self.pastas.count()):
            it = self.pastas.item(i)
            if it.data(Qt.UserRole) in contas:
                it.setData(Qt.UserRole + 2, contas[it.data(Qt.UserRole)])

    def _vigiar_banco(self):
        """Outra janela/processo (Nota Rápida) gravou? Atualiza as listas (o editor só se não houver edição)."""
        if not self.isVisible():
            return
        v = self.banco.versao()
        if v != self.versao:
            self.versao = v
            self.recarregar()

    def recarregar(self):
        if self.ed.document().isModified():
            self.salvar()
        self.encher_pastas()
        atual = self.atual
        self.encher_notas()
        if atual == self.atual and atual and not self.ed.hasFocus():
            n = self.banco.nota(atual)
            if n and n['html'] != self.ed.toHtml():
                pos = self.ed.textCursor().position()
                self.ed.carregar(n)
                c = self.ed.textCursor()
                c.setPosition(min(pos, len(self.ed.toPlainText())))
                self.ed.setTextCursor(c)

    def nova_nota(self):
        self.salvar()
        pasta = self.pasta_atual if self.pasta_atual not in (None, APAGADAS) else PASTA_NOTAS
        if self.busca.text():
            self.busca.clear()
        anterior = self.atual
        ident = self.banco.nova_nota(pasta)
        if pasta != self.pasta_atual:
            self.pasta_atual = pasta
        self.atual = ident
        self.encher_pastas()
        self.encher_notas()
        self.abrir_nota(ident)
        self._descartar_vazia(anterior, ident)
        self.ed.setFocus()
        return ident

    def nota_selecionada(self):
        return self.atual

    def apagar_nota(self, ident=None):
        ident = ident or self.atual
        if not ident:
            return
        if ident == self.atual:
            self.salvar()
        linha = self.lista.currentRow()
        self.banco.apagar(ident)
        self.atual = None
        self.encher_pastas()
        self.encher_notas(False)
        # seleciona a vizinha
        notas = [i for i in range(self.lista.count()) if self.lista.item(i).data(Qt.UserRole + 1) == 'nota']
        if notas:
            alvo = min(notas, key=lambda i: abs(i - linha))
            self.lista.setCurrentRow(alvo)

    def recuperar_nota(self):
        if self.atual:
            self.banco.recuperar(self.atual)
            self.encher_pastas()
            self.encher_notas(False)

    def fixar_nota(self, ident=None):
        ident = ident or self.atual
        n = self.banco.nota(ident) if ident else None
        if n and not n['apagada']:
            self.salvar()
            self.banco.fixar(ident, not n['fixada'])
            self.encher_notas()
            self.abrir_nota(ident) if ident == self.atual else None

    def duplicar_nota(self):
        if not self.atual:
            return
        self.salvar()
        n = self.banco.nota(self.atual)
        ident = self.banco.nova_nota(n['pasta'] if not n['apagada'] else PASTA_NOTAS, n['html'], n['texto'],
                                     n['marcas'])
        self.atual = ident
        self.encher_pastas()
        self.encher_notas()
        return ident

    def mover_nota(self, ident, pasta):
        if ident == self.atual:
            self.salvar()
        self.banco.mover(ident, pasta)
        self.encher_pastas()
        self.encher_notas()

    def _menu_nota(self, pos):
        it = self.lista.itemAt(pos)
        if not it or it.data(Qt.UserRole + 1) != 'nota':
            return
        ident = it.data(Qt.UserRole)
        n = self.banco.nota(ident)
        m = QMenu(self)
        if n['apagada']:
            m.addAction('Recuperar', lambda: (self.banco.recuperar(ident), self.encher_pastas(), self.encher_notas()))
            m.addAction('Apagar de Vez', lambda: self.apagar_nota(ident))
        else:
            m.addAction('Desafixar Nota' if n['fixada'] else 'Fixar Nota', lambda: self.fixar_nota(ident))
            mv = m.addMenu('Mover para')
            for x in self.banco.pastas():
                if x['id'] != n['pasta']:
                    mv.addAction(x['nome'], lambda p=x['id']: self.mover_nota(ident, p))
            m.addSeparator()
            m.addAction('Apagar', lambda: self.apagar_nota(ident))
        m.popup(self.lista.mapToGlobal(pos))
        return m

    # ---------- vista
    def ver_galeria(self, v):
        self.salvar()
        self.galeria = bool(v)
        self.cfg['galeria'] = self.galeria
        gravar_cfg(self.cfg)
        self._aplicar_vista()
        self._marcar_vista()
        self.encher_notas()

    def _aplicar_vista(self):
        if self.galeria:
            self.lista.setViewMode(QListView.IconMode)
            self.lista.setResizeMode(QListView.Adjust)
            self.lista.setMovement(QListView.Static)
            self.lista.setSpacing(4)
            self.lista.setUniformItemSizes(True)
            self.direita.hide()
        else:
            self.lista.setViewMode(QListView.ListMode)
            self.lista.setSpacing(0)
            self.lista.setUniformItemSizes(False)
            self.direita.show()

    def _marcar_vista(self):
        if hasattr(self, 'a_lista'):
            self.a_lista.setChecked(not self.galeria)
            self.a_galeria.setChecked(self.galeria)
            for k, a in self.a_ordem.items():
                a.setChecked(k == self.ordem)

    def ordenar(self, k):
        self.ordem = k
        self.cfg['ordem'] = k
        gravar_cfg(self.cfg)
        self._marcar_vista()
        self.encher_notas()

    def alternar_pastas(self):
        self.lateral.setVisible(not self.lateral.isVisible())
        self.cfg['pastas'] = self.lateral.isVisible()
        gravar_cfg(self.cfg)

    def miniatura(self, nome, tam):
        k = (nome, tam)
        if k not in self.minis:
            img = QImage(os.path.join(self.banco.anexos, nome))
            self.minis[k] = QPixmap.fromImage(img.scaled(tam * 2, tam * 2, Qt.KeepAspectRatioByExpanding,
                                                         Qt.SmoothTransformation)) if not img.isNull() else None
        return self.minis[k]

    # ---------- formatação
    def _fmt(self, qual):
        f = QTextCharFormat()
        cf = self.ed.currentCharFormat()
        if qual == 'negrito':
            f.setFontWeight(QFont.Normal if cf.fontWeight() > QFont.Normal else QFont.Bold)
        elif qual == 'italico':
            f.setFontItalic(not cf.fontItalic())
        elif qual == 'sublinhado':
            f.setFontUnderline(not cf.fontUnderline())
        elif qual == 'tachado':
            f.setFontStrikeOut(not cf.fontStrikeOut())
        self.ed.mergeCurrentCharFormat(f)

    def destacar(self, cor):
        c = self.ed.textCursor()
        if not c.hasSelection():
            c.select(QTextCursor.WordUnderCursor)
        f = QTextCharFormat()
        if cor:
            f.setForeground(QColor(cor))
            c.mergeCharFormat(f)
        else:
            # tira só a cor, mantendo o resto
            ini, fim = c.selectionStart(), c.selectionEnd()
            s = QTextCursor(self.ed.document())
            for pos in range(ini, fim):
                s.setPosition(pos)
                s.setPosition(pos + 1, QTextCursor.KeepAnchor)
                g = s.charFormat()
                if not g.isAnchor():
                    g.clearForeground()
                    s.setCharFormat(g)

    def pedir_link(self, texto=None, url=None):
        if texto is None:
            c = self.ed.textCursor()
            d = DialogoLink(self, c.selectedText())
            if not d.exec_() or not d.url.text().strip():
                return
            texto, url = d.texto.text().strip(), d.url.text().strip()
        if not re.match(r'^[a-z][a-z0-9+.-]*:', url):
            url = 'https://' + url
        self.ed.inserir_link(texto, url)

    def escolher_imagem(self):
        arqs, _ = QFileDialog.getOpenFileNames(self, 'Inserir Imagem', os.path.expanduser('~/Imagens'),
                                               'Imagens (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.heic)')
        for a in arqs:
            img = QImage(a)
            if not img.isNull():
                self.ed.inserir_imagem(img)

    # ---------- exportar / importar / imprimir
    def exportar_nota(self, ext, destino=None):
        if not self.atual:
            return
        self.salvar()
        n = self.banco.nota(self.atual)
        if destino is None:
            nome = re.sub(r'[/\\:*?"<>|]', '-', n['titulo'] or 'Nota')[:80] + ext
            filtro = {'.pdf': 'PDF (*.pdf)', '.txt': 'Texto (*.txt)', '.md': 'Markdown (*.md)'}[ext]
            destino, _ = QFileDialog.getSaveFileName(self, 'Exportar', os.path.join(os.path.expanduser('~'), nome),
                                                     filtro)
            if not destino:
                return
        if not destino.lower().endswith(ext):
            destino += ext
        return exportar(n, self.banco, destino)

    def importar_arquivos(self, caminhos=None):
        if caminhos is None:
            caminhos, _ = QFileDialog.getOpenFileNames(self, 'Importar para Notas', os.path.expanduser('~'),
                                                       'Texto, Markdown e HTML (*.txt *.md *.markdown *.html *.htm)')
        pasta = self.pasta_atual if self.pasta_atual not in (None, APAGADAS) else PASTA_NOTAS
        ids = [importar(c, self.banco, pasta) for c in caminhos]
        if ids:
            self.atual = ids[-1]
            self.encher_pastas()
            self.encher_notas()
        return ids

    def copiar_nota(self):
        self.salvar()
        if self.atual:
            n = self.banco.nota(self.atual)
            m = QMimeData()
            m.setHtml(html_para_fora(n['html'], self.banco.anexos))
            m.setText(n['texto'])
            QApplication.clipboard().setMimeData(m)

    def imprimir(self):
        if not self.atual:
            return
        self.salvar()
        from PyQt5.QtPrintSupport import QPrintDialog, QPrinter
        pr = QPrinter(QPrinter.HighResolution)
        if QPrintDialog(pr, self).exec_():
            documento_para_fora(self.banco.nota(self.atual), self.banco).print_(pr)

    def closeEvent(self, e):
        self.salvar()
        self._descartar_vazia(self.atual, None)
        if self.isVisible():
            self.cfg['tamanho'] = [self.width(), self.height()]
            self.cfg['divisoes'] = self.sp.sizes()
        gravar_cfg(self.cfg)
        super().closeEvent(e)

    def mostrar_nota(self, ident):
        n = self.banco.nota(ident)
        if n:
            self.salvar()
            self.pasta_atual = APAGADAS if n['apagada'] else n['pasta']
            self.atual = ident
            self.encher_pastas()
            self.encher_notas()


def nome_computador():
    try:
        sys.path.insert(0, os.path.join(AQUI, '..', 'comum'))
        import marca
        return marca.nome('computador', 'computador').replace('computador', 'Computador')
    except Exception:
        return 'Computador'


# ---------------------------------------------------------------- Nota Rápida

class NotaRapida(QWidget):
    """Janelinha flutuante (sempre na frente) com uma nota da pasta Notas Rápidas."""

    def __init__(self, banco, ident=None, janela=None):
        super().__init__(None, Qt.Window | Qt.WindowStaysOnTopHint)
        self.banco, self.janela = banco, janela
        self.setWindowTitle('Nota Rápida')
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(380, 320)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        topo = QWidget()
        topo.setObjectName('topo')
        topo.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(topo)
        h.setContentsMargins(8, 4, 8, 4)
        h.setSpacing(2)
        self.b_estilo = Botao('Aa', 'Estilos')
        self.b_estilo.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        for k, rot, px, peso, _ in ESTILOS:
            a = m.addAction(rot, lambda k=k: self.ed.estilo(k))
            a.setFont(fonte(min(px, 18), peso))
        m.addSeparator()
        m.addAction('Lista com Marcadores', lambda: self.ed.estilo('marcadores'))
        m.addAction('Lista Numerada', lambda: self.ed.estilo('numerada'))
        self.b_estilo.setMenu(m)
        h.addWidget(self.b_estilo)
        h.addWidget(Botao('checklist', 'Checklist', lambda: self.ed.estilo('checklist')))
        h.addWidget(Botao('link', 'Adicionar Link', self._link))
        h.addStretch(1)
        h.addWidget(Botao('abrir', 'Abrir em Notas', self.abrir_em_notas))
        v.addWidget(topo)
        self.ed = Editor(banco)
        v.addWidget(self.ed, 1)
        self.ed.alterado.connect(lambda: self.timer.start())
        self.timer = QTimer(self, singleShot=True, interval=500)
        self.timer.timeout.connect(self.salvar)
        for tecla, f in (('Ctrl+Shift+L', lambda: self.ed.estilo('checklist')), ('Ctrl+Shift+U', self.ed.marcar_item),
                         ('Ctrl+Shift+T', lambda: self.ed.estilo('titulo')), ('Ctrl+W', self.close),
                         ('Ctrl+B', lambda: self._fmt('b')), ('Ctrl+I', lambda: self._fmt('i'))):
            a = QAction(self)
            a.setShortcut(QKeySequence(tecla))
            a.triggered.connect(f)
            self.addAction(a)
        self.ident = ident
        n = banco.nota(ident) if ident else None
        if n:
            self.ed.carregar(n)
        else:
            self.ident = None
            self.ed.comecar_com_titulo()
        self.estilo()

    def estilo(self):
        c = cores()
        self.setPalette(paleta())
        self.setStyleSheet(f"""QWidget#topo {{ background: {css(c['barra'])}; border-bottom: 1px solid {css(c['linha'])}; }}
            QTextEdit {{ background: {css(c['papel'])}; color: {css(c['texto'])}; border: none; }}
            QToolButton {{ border: none; border-radius: 6px; }} QToolButton::menu-indicator {{ image: none; }}""")

    def _fmt(self, k):
        f = QTextCharFormat()
        cf = self.ed.currentCharFormat()
        if k == 'b':
            f.setFontWeight(QFont.Normal if cf.fontWeight() > QFont.Normal else QFont.Bold)
        else:
            f.setFontItalic(not cf.fontItalic())
        self.ed.mergeCurrentCharFormat(f)

    def _link(self):
        d = DialogoLink(self, self.ed.textCursor().selectedText())
        if d.exec_() and d.url.text().strip():
            u = d.url.text().strip()
            self.ed.inserir_link(d.texto.text().strip(), u if ':' in u else 'https://' + u)

    def salvar(self):
        self.timer.stop()
        texto = self.ed.toPlainText()
        if not self.ident:
            if not texto.strip():
                return
            self.ident = self.banco.nova_nota(PASTA_RAPIDAS, self.ed.toHtml(), texto, self.ed.marcas())
        elif self.ed.document().isModified():
            self.banco.gravar(self.ident, self.ed.toHtml(), texto, self.ed.marcas())
        self.ed.document().setModified(False)
        if self.janela:
            self.janela.recarregar()

    def abrir_em_notas(self):
        self.salvar()
        j = janela_principal(self.banco)
        if self.ident:
            j.mostrar_nota(self.ident)
        j.show()
        j.raise_()
        j.activateWindow()
        self.close()

    def closeEvent(self, e):
        self.salvar()
        if self.ident:
            n = self.banco.nota(self.ident)
            if n and not (n['texto'] or '').strip():
                self.banco.destruir(self.ident)
        super().closeEvent(e)


JANELA = []
RAPIDAS = []


def janela_principal(banco=None):
    if not JANELA:
        JANELA.append(Janela(banco))
    return JANELA[0]


def abrir_rapida(banco, janela=None, agora=None):
    """Retoma a última Nota Rápida (editada há menos de 8 h) ou começa uma nova."""
    agora = agora or time.time()
    u = banco.ultima_rapida()
    ident = u['id'] if u and agora - u['editada'] < 8 * 3600 else None
    w = NotaRapida(banco, ident, janela or (JANELA[0] if JANELA else None))
    geo = QApplication.primaryScreen().availableGeometry()
    w.move(geo.right() - w.width() - 24, geo.bottom() - w.height() - 90)
    w.show()
    w.raise_()
    w.activateWindow()
    w.ed.setFocus()
    RAPIDAS[:] = [x for x in RAPIDAS if x.isVisible()] + [w]
    return w


def main():
    if '--version' in sys.argv:
        print(f'{APP_ID} {__version__}')
        return
    pedido = {'rapida': '--nota-rapida' in sys.argv}
    arqs = [os.path.abspath(a) for a in sys.argv[1:] if not a.startswith('-') and os.path.isfile(a)]
    if arqs:
        pedido['importar'] = arqs
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    s = QLocalSocket()
    s.connectToServer(servidor())
    if s.waitForConnected(300):
        s.write(json.dumps(pedido).encode() + b'\n')
        s.waitForBytesWritten(1000)
        s.disconnectFromServer()
        return
    QLocalServer.removeServer(servidor())
    srv = QLocalServer()
    srv.listen(servidor())
    app.setApplicationName(APP_NOME)
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(QIcon.fromTheme(APP_ID))
    app.setPalette(paleta())
    if macmenu:
        macmenu.instalar(app)
    banco = Banco()

    def atender(p):
        if p.get('rapida'):
            abrir_rapida(banco)
            return
        j = janela_principal(banco)
        if p.get('importar'):
            j.importar_arquivos(p['importar'])
        j.show()
        j.raise_()
        j.activateWindow()

    def chegou():
        c = srv.nextPendingConnection()

        def ler():
            if c.canReadLine():
                try:
                    atender(json.loads(bytes(c.readLine()).decode()))
                except ValueError:
                    atender({})
        c.readyRead.connect(ler)
        if c.bytesAvailable():
            ler()
    srv.newConnection.connect(chegou)
    app._srv = srv
    atender(pedido)
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
