'Engenharia Holográfica 1.3: editor local e bancada 3D com objetos persistentes.'
from pathlib import Path
import json, math, re
from copy import deepcopy
from threading import Thread
from core.montagens import normalizar, localizar, gerar_montagem, verificar_cena, verificar_sobreposicoes
import PySide6.QtCore

from PySide6.QtCore import Qt, Signal, QPointF, QDir, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF, QLinearGradient
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QFrame,
    QLabel, QPushButton, QLineEdit, QTextEdit, QPlainTextEdit, QFileDialog, QFileSystemModel,
    QTreeView, QTabWidget, QMessageBox, QInputDialog, QStatusBar, QComboBox, QMenu, QToolButton)


class Viewport3D(QWidget):
    scene_changed = Signal()
    alteracao_feita = Signal(int)
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 320)
        self.yaw, self.pitch, self.zoom = 28.0, -18.0, 1.0
        self.objects = []
        self.selected = -1
        self.mode = 'Mover'
        self._drag = None
        self.explodido=0.0
        self._posicoes_exibidas={}
        self.ocultos=set()
        self.setMouseTracking(True)

    def add_object(self, kind, name=None):
        count = sum(1 for o in self.objects if o['kind'] == kind) + 1
        labels = {'Cubo':'Cubo','Esfera':'Esfera','Cilindro':'Cilindro','Cone':'Cone'}
        self.objects.append({'name': name or f"{labels.get(kind, kind)} {count}", 'kind': kind,
                             'pos':[0.0, 0.0, 0.0], 'rot':[0.0, 0.0, 0.0], 'scale':[1.0,1.0,1.0]})
        self.selected = len(self.objects)-1
        self.update(); self.scene_changed.emit()

    def load_scene(self, items):
        self.objects = [o for o in items if isinstance(o, dict)
                        and o.get('kind') in ('Cubo', 'Esfera', 'Cilindro', 'Cone', 'Malha')
                        and all(isinstance(o.get(k), list) and len(o[k]) == 3
                                for k in ('pos', 'rot', 'scale'))] if isinstance(items, list) else []
        self.selected = 0 if self.objects else -1
        self.update()

    def _vertices_edges(self, obj):
        kind = obj['kind']; n=16
        if kind == 'Malha':
            return obj['vertices'], obj['arestas']
        if kind == 'Cubo':
            v=[(x,y,z) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
            e=[(0,1),(1,3),(3,2),(2,0),(4,5),(5,7),(7,6),(6,4),(0,4),(1,5),(2,6),(3,7)]
            return v,e
        if kind == 'Esfera':
            v=[]; e=[]
            for lat in range(1,8):
                phi=-math.pi/2 + math.pi*lat/8
                for j in range(n):
                    a=2*math.pi*j/n; v.append((math.cos(phi)*math.cos(a), math.sin(phi), math.cos(phi)*math.sin(a)))
            for r in range(7):
                for j in range(n):
                    i=r*n+j; e.append((i,r*n+(j+1)%n))
                    if r<6: e.append((i,(r+1)*n+j))
            for y in (-1,1):
                base=len(v)
                for j in range(n):
                    a=2*math.pi*j/n; v.append((math.cos(a),y,math.sin(a)))
                    e.append((base+j,base+(j+1)%n))
            return v,e
        # Cilindro e cone: duas circunferências (ou ápice) ligadas por geratrizes.
        v=[]; e=[]
        for y in (-1,1) if kind=='Cilindro' else (-1,):
            base=len(v)
            for j in range(n):
                a=2*math.pi*j/n; v.append((math.cos(a),y,math.sin(a)))
                e.append((base+j,base+(j+1)%n))
        if kind=='Cilindro':
            for j in range(n): e.append((j,n+j))
        else:
            apex=len(v); v.append((0,1,0))
            for j in range(n): e.append((j,apex))
        return v,e

    def _project(self, point, obj):
        x,y,z=point; sx,sy,sz=obj.get('scale',[1,1,1]); x*=sx; y*=sy; z*=sz
        rx,ry,rz=[math.radians(a) for a in obj.get('rot',[0,0,0])]
        # Euler rotations X, Y, Z.
        y,z=y*math.cos(rx)-z*math.sin(rx), y*math.sin(rx)+z*math.cos(rx)
        x,z=x*math.cos(ry)+z*math.sin(ry), -x*math.sin(ry)+z*math.cos(ry)
        x,y=x*math.cos(rz)-y*math.sin(rz), x*math.sin(rz)+y*math.cos(rz)
        pos=self._posicoes_exibidas.get(id(obj),obj['pos'])
        x+=pos[0]; y+=pos[1]; z+=pos[2]
        a,b=math.radians(self.yaw),math.radians(self.pitch)
        x1=x*math.cos(a)-z*math.sin(a); z1=x*math.sin(a)+z*math.cos(a)
        y1=y*math.cos(b)-z1*math.sin(b); z2=y*math.sin(b)+z1*math.cos(b)
        scale=min(self.width(),self.height())*.19*self.zoom
        persp=4.5/max(0.5, 4.5+z2)
        return PySide6.QtCore.QPointF(self.width()/2+x1*scale*persp, self.height()/2-y1*scale*persp)

    def paintEvent(self, event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fundo=QLinearGradient(0,0,self.width(),self.height())
        fundo.setColorAt(0,QColor('#071824')); fundo.setColorAt(.55,QColor('#08131e')); fundo.setColorAt(1,QColor('#03080f'))
        p.fillRect(self.rect(),fundo)
        w,h=self.width(),self.height(); p.setPen(QPen(QColor(24,91,111,65),1))
        for x in range(0,w,36): p.drawLine(x,0,x,h)
        for y in range(0,h,36): p.drawLine(0,y,w,y)
        # Eixos de referência
        origin=PySide6.QtCore.QPointF(w/2,h/2); p.setPen(QPen(QColor('#24566a'),1,PySide6.QtCore.Qt.PenStyle.DashLine)); p.drawLine(0,int(origin.y()),w,int(origin.y())); p.drawLine(int(origin.x()),0,int(origin.x()),h)
        self._posicoes_exibidas={}
        if self.explodido:
            grupos={}
            for obj in self.objects: grupos.setdefault(obj.get('grupo','cena'),[]).append(obj)
            for grupo in grupos.values():
                centro=[sum(o['pos'][k] for o in grupo)/len(grupo) for k in range(3)]
                for obj in grupo:
                    self._posicoes_exibidas[id(obj)]=[obj['pos'][k]+
                        (obj['pos'][k]-centro[k])*self.explodido+
                        (0.12*self.explodido if k==1 else 0) for k in range(3)]
        for idx,obj in enumerate(self.objects):
            if idx in self.ocultos: continue
            if obj.get('faces'):
                self._pintar_malha(p,obj,idx==self.selected)
                continue
            verts,edges=self._vertices_edges(obj); pts=[self._project(v,obj) for v in verts]
            color=QColor('#63f0ff' if idx==self.selected else '#4a9fb4')
            caneta=QPen(color); caneta.setWidthF(2 if idx==self.selected else 1.4); p.setPen(caneta)
            for i,j in edges: p.drawLine(pts[i],pts[j])
            if idx==self.selected:
                c=self._project((0,0,0),obj); p.setBrush(QColor('#b7f8ff')); p.setPen(PySide6.QtCore.Qt.PenStyle.NoPen); p.drawEllipse(c,4,4)
        p.setPen(QColor('#9bdce8')); p.setFont(QFont('Consolas',9))
        p.drawText(16,23,f'VIEWPORT 3D  •  {self.mode.upper()}  •  ARRASTE OBJETO / GIRE COM BOTÃO DIREITO')
        p.drawText(16,h-14,f'OBJETOS: {len(self.objects)}   |   ZOOM: {self.zoom:.1f}x')
        p.end()

    def _pintar_malha(self,p,obj,selecionado):
        import numpy as np
        v=np.asarray(obj['vertices'],dtype=float)*np.asarray(obj['scale'])
        rx,ry,rz=np.radians(obj['rot'])
        for eixo,a in enumerate((rx,ry,rz)):
            c,s=math.cos(a),math.sin(a)
            if eixo==0: v[:,[1,2]]=v[:,[1,2]] @ np.array([[c,s],[-s,c]])
            elif eixo==1: v[:,[0,2]]=v[:,[0,2]] @ np.array([[c,-s],[s,c]])
            else: v[:,[0,1]]=v[:,[0,1]] @ np.array([[c,s],[-s,c]])
        v+=np.asarray(self._posicoes_exibidas.get(id(obj),obj['pos']))
        a,b=math.radians(self.yaw),math.radians(self.pitch)
        x=v[:,0]*math.cos(a)-v[:,2]*math.sin(a)
        z=v[:,0]*math.sin(a)+v[:,2]*math.cos(a)
        y=v[:,1]*math.cos(b)-z*math.sin(b)
        depth=v[:,1]*math.sin(b)+z*math.cos(b)
        fator=4.5/np.maximum(.5,4.5+depth)*min(self.width(),self.height())*.19*self.zoom
        xy=np.column_stack((self.width()/2+x*fator,self.height()/2-y*fator))
        faces=np.asarray(obj['faces'],dtype=int)
        # Mantém a malha completa no arquivo e reduz apenas o desenho interativo.
        if len(faces)>12000: faces=faces[::math.ceil(len(faces)/12000)]
        ordem=np.argsort(depth[faces].mean(axis=1))[::-1]
        cor=obj.get('cor',[155,180,200])
        p.setPen(Qt.PenStyle.NoPen)
        cores=obj.get('cores_faces')
        indices=np.arange(0,len(obj['faces']),math.ceil(len(obj['faces'])/12000)) if len(obj['faces'])>12000 else np.arange(len(faces))
        for indice in ordem:
            f=faces[indice]
            tri=v[f]; normal=np.cross(tri[1]-tri[0],tri[2]-tri[0])
            brilho=.45+.55*abs(float(normal[1]))/max(float(np.linalg.norm(normal)),1e-10)
            cor_atual=cores[int(indices[indice])] if cores else cor
            p.setBrush(QColor(*(min(255,int(c*brilho)) for c in cor_atual)))
            p.drawPolygon(QPolygonF([QPointF(float(xy[i,0]),float(xy[i,1])) for i in f]))
        if selecionado:
            p.setPen(QPen(QColor('#63f0ff'),2)); p.setBrush(QColor('#63f0ff'))
            c=self._project((0,0,0),obj); p.drawEllipse(c,3,3)

    def mousePressEvent(self,event):
        if event.button()==PySide6.QtCore.Qt.MouseButton.RightButton:
            self._drag=('orbit',event.position().toPoint()); self.setCursor(PySide6.QtCore.Qt.CursorShape.ClosedHandCursor); return
        if event.button()==PySide6.QtCore.Qt.MouseButton.LeftButton:
            pos=event.position(); best=None; dist=10**9
            for i,obj in enumerate(self.objects):
                if i in self.ocultos: continue
                q=self._project((0,0,0),obj); d=(q.x()-pos.x())**2+(q.y()-pos.y())**2
                if d<dist: best,dist=i,d
            if best is not None and dist<10000: self.selected=best
            self._drag=('object',event.position().toPoint()) if self.selected>=0 else None
            self.update(); self.scene_changed.emit()

    def mouseMoveEvent(self,event):
        if not self._drag: return
        p=event.position().toPoint(); old=self._drag[1]; dx,dy=p.x()-old.x(),p.y()-old.y(); self._drag=(self._drag[0],p)
        if self._drag[0]=='orbit':
            self.yaw=(self.yaw+dx*.6)%360; self.pitch=max(-89,min(89,self.pitch+dy*.6))
        elif self.selected>=0:
            o=self.objects[self.selected]
            if self.mode=='Mover': o['pos'][0]+=dx*.018; o['pos'][1]-=dy*.018
            elif self.mode=='Girar': o['rot'][1]+=dx*.8; o['rot'][0]+=dy*.8
            else:
                factor=max(.1,1+(dx-dy)*.008); o['scale']=[max(.1,min(8,v*factor)) for v in o['scale']]
        self.update()

    def mouseReleaseEvent(self,event):
        if self._drag and self._drag[0]=='object' and self.selected>=0:
            self.scene_changed.emit()
            self.alteracao_feita.emit(self.selected)
        self._drag=None; self.setCursor(PySide6.QtCore.Qt.CursorShape.ArrowCursor)
    def wheelEvent(self,event): self.zoom=max(.3,min(3.0,self.zoom*(1.12 if event.angleDelta().y()>0 else .89))); self.update()


class EngenhariaHolografica(QMainWindow):
    comando_enviado = Signal(str)
    montagem_pronta = Signal(object)
    visual_pronto = Signal(str)
    catalogo_pronto = Signal(object)
    def __init__(self,parent=None):
        super().__init__(parent); self.setWindowTitle('J.A.R.V.I.S. | Engenharia Holográfica'); self.resize(1500,900); self.setMinimumSize(1050,650)
        self.current_file=None; self.workspace=Path.home()/'Documents'
        self._historico=[]; self._gerando=False; self._revisao=0
        self._simulando=False
        self._monitor_visual=False; self._analise_visual_em_curso=False
        self._token_sketchfab=''
        self.visual_pronto.connect(self._receber_visual)
        self.catalogo_pronto.connect(self._receber_catalogo)
        self.montagem_pronta.connect(self._receber_montagem)
        self._apply_style(); self._build_ui(); self._set_workspace(self.workspace); self.statusBar().showMessage('E.H. pronta • bancada 3D e editor disponíveis')
    def _apply_style(self):
        self.setStyleSheet('''QMainWindow,QWidget{background:#07101a;color:#d8f5fb} QFrame#panel{background:#0a1926;border:1px solid #17465a;border-radius:8px} QLabel#eyebrow{color:#56dff4;font:bold 9pt Consolas} QLabel#muted{color:#7fa8b5} QPushButton{background:#102638;border:1px solid #20546a;border-radius:5px;padding:7px 10px;color:#c9f4fb} QPushButton:hover{background:#174158;border-color:#48d9ef} QLineEdit,QPlainTextEdit,QTextEdit,QTreeView,QComboBox{background:#050c14;color:#d8f5fb;border:1px solid #17465a;border-radius:5px;padding:6px;selection-background-color:#17627a} QTabWidget::pane{border:1px solid #17465a} QTabBar::tab{background:#0b1b29;padding:9px 16px;border:1px solid #17465a} QTabBar::tab:selected{background:#12364a;color:#70eaff} QStatusBar{color:#7fa8b5}''')
    def _build_ui(self):
        root=QWidget(); self.setCentralWidget(root); outer=QVBoxLayout(root); outer.setContentsMargins(14,12,14,10); outer.setSpacing(9)
        header=QHBoxLayout(); brand=QVBoxLayout(); title=QLabel('ENGENHARIA HOLOGRÁFICA'); title.setFont(QFont('Segoe UI',17,QFont.Weight.Bold)); sub=QLabel('LABORATÓRIO DIGITAL  /  J.A.R.V.I.S.'); sub.setObjectName('muted'); brand.addWidget(title); brand.addWidget(sub); header.addLayout(brand); header.addStretch()
        self.workspace_label=QLabel('WORKSPACE: —'); self.workspace_label.setObjectName('muted'); header.addWidget(self.workspace_label); ob=QPushButton('Abrir pasta'); ob.clicked.connect(self._choose_workspace); header.addWidget(ob); back=QPushButton('← Voltar ao JARVIS'); back.clicked.connect(self.hide); header.addWidget(back); outer.addLayout(header)
        split=QSplitter(PySide6.QtCore.Qt.Orientation.Horizontal); left=QFrame(); left.setObjectName('panel'); left.setMinimumWidth(190); left.setMaximumWidth(290); lv=QVBoxLayout(left); lv.setContentsMargins(9,10,9,9); lv.addWidget(self._label('EXPLORADOR DE PROJETOS'))
        actions=QHBoxLayout(); nf=QPushButton('+ Arquivo'); nf.clicked.connect(self._new_file); nd=QPushButton('+ Pasta'); nd.clicked.connect(self._new_folder); actions.addWidget(nf); actions.addWidget(nd); lv.addLayout(actions)
        self.fs_model=QFileSystemModel(self); self.fs_model.setFilter(QDir.Filter.AllEntries|QDir.Filter.NoDotAndDotDot); self.tree=QTreeView(); self.tree.setModel(self.fs_model); self.tree.setHeaderHidden(True)
        for col in range(1,4): self.tree.hideColumn(col)
        self.tree.doubleClicked.connect(self._open_index); lv.addWidget(self.tree,1); split.addWidget(left)
        self.explorador=left
        center=QFrame(); center.setObjectName('panel'); cv=QVBoxLayout(center); cv.setContentsMargins(9,9,9,9); bar=QHBoxLayout(); self.file_label=QLabel('Nenhum arquivo aberto'); self.file_label.setObjectName('eyebrow'); bar.addWidget(self.file_label); bar.addStretch(); save=QPushButton('Salvar  Ctrl+S'); save.clicked.connect(self._save_file); bar.addWidget(save); cv.addLayout(bar)
        self.tabs=QTabWidget(); ep=QWidget(); ev=QVBoxLayout(ep); ev.setContentsMargins(0,0,0,0); self.editor=QPlainTextEdit(); self.editor.setFont(QFont('Consolas',10)); self.editor.setPlaceholderText('Abra um arquivo no explorador ou crie um novo.'); ev.addWidget(self.editor); self.tabs.addTab(ep,'⌘  Código')
        mp=QWidget(); mv=QVBoxLayout(mp); mv.setContentsMargins(0,0,0,0); tools=QHBoxLayout(); tools.addWidget(QLabel('OBJETO:')); self.object_select=QComboBox(); self.object_select.currentIndexChanged.connect(self._select_object); tools.addWidget(self.object_select)
        for mode in ('Mover','Girar','Escalar'):
            b=QPushButton(mode); b.clicked.connect(lambda checked=False,m=mode:self._set_mode(m)); tools.addWidget(b)
        tools.addStretch(); add=QPushButton('+ Adicionar objeto'); add.clicked.connect(self._add_dialog); tools.addWidget(add); importar=QPushButton('Importar OBJ/STL'); importar.clicked.connect(self._importar_modelo); tools.addWidget(importar); reset=QPushButton('Redefinir câmera'); reset.clicked.connect(self._reset_view); tools.addWidget(reset); mv.addLayout(tools)
        edicao=QHBoxLayout()
        for titulo, acao in [('Criar montagem com IA', self._pedir_montagem),
                             ('Remover selecionado', self._remover_selecionado),
                             ('Desfazer remoção/adição', self._desfazer),
                             ('Verificar cena', self._verificar),
                             ('Configurar movimento', self._configurar_movimento),
                             ('Iniciar / parar simulação', self._alternar_simulacao),
                             ('Visão periódica', self._alternar_visao)]:
            botao=QPushButton(titulo); botao.clicked.connect(acao); edicao.addWidget(botao)
        edicao.addStretch(); mv.addLayout(edicao)
        reais=QHBoxLayout()
        for titulo,acao in [('Buscar modelos reais · Poly Haven',self._buscar_reais),
                            ('Buscar · Sketchfab',self._buscar_sketchfab),
                            ('Abrir glTF local',self._abrir_gltf),
                            ('Mover modelo inteiro',self._mover_grupo),
                            ('Remover modelo inteiro',self._remover_grupo),
                            ('Avaliar alteração',self._avaliar_proposta)]:
            botao=QPushButton(titulo); botao.clicked.connect(acao); reais.addWidget(botao)
        reais.addStretch(); mv.addLayout(reais)
        self.opcoes_avancadas=QWidget()
        avancadas=QVBoxLayout(self.opcoes_avancadas)
        avancadas.setContentsMargins(0,0,0,0)
        for layout in (tools,edicao,reais):
            mv.removeItem(layout)
            recipiente=QWidget()
            linha=QHBoxLayout(recipiente)
            linha.setContentsMargins(0,0,0,0)
            while layout.count():
                item=layout.takeAt(0)
                if item.widget(): linha.addWidget(item.widget())
            avancadas.addWidget(recipiente)
        mv.addWidget(self.opcoes_avancadas)
        self.opcoes_avancadas.hide()
        acesso=QHBoxLayout()
        for titulo,acao in [('Montagem',lambda:self._mostrar_explodido(False)),
                            ('Vista explodida',lambda:self._mostrar_explodido(True)),
                            ('Enquadrar',self._enquadrar),('Restaurar',self._desfazer)]:
            b=QPushButton(titulo); b.clicked.connect(acao); acesso.addWidget(b)
        acesso.addStretch()
        alternar=QPushButton('Ferramentas'); alternar.setCheckable(True)
        alternar.toggled.connect(self.opcoes_avancadas.setVisible); acesso.addWidget(alternar)
        arquivos=QPushButton('Arquivos'); arquivos.setCheckable(True)
        arquivos.toggled.connect(self.explorador.setVisible); acesso.addWidget(arquivos)
        mv.addLayout(acesso)
        self.viewport=Viewport3D(); self.viewport.scene_changed.connect(self._scene_changed); mv.addWidget(self.viewport,1)
        self.viewport.alteracao_feita.connect(self._avaliar_modificacao)
        self.propriedades=QLabel('Nenhum objeto selecionado'); self.propriedades.setObjectName('muted'); self.propriedades.setWordWrap(True); mv.addWidget(self.propriedades)
        self.telemetria=QLabel('Telemetria local indisponível'); self.telemetria.setObjectName('muted'); mv.addWidget(self.telemetria)
        self.timer_dados=QTimer(self); self.timer_dados.setInterval(5000); self.timer_dados.timeout.connect(self._atualizar_telemetria)
        self.timer_simulacao=QTimer(self); self.timer_simulacao.setInterval(40)
        self.timer_simulacao.timeout.connect(self._passo_simulacao)
        self.timer_visao=QTimer(self); self.timer_visao.setInterval(60000)
        self.timer_visao.timeout.connect(self._analisar_bancada)
        self.estado_cena=QLabel('Monitoramento da cena ativo quando a bancada estiver visível.')
        self.estado_cena.setObjectName('muted'); self.estado_cena.setWordWrap(True); mv.addWidget(self.estado_cena)
        hint=QLabel('Selecione um objeto e arraste para transformar. Botão direito gira a câmera; roda do mouse aproxima/afasta. A cena é salva na pasta workspace.'); hint.setObjectName('muted'); hint.setWordWrap(True); mv.addWidget(hint); self.tabs.addTab(mp,'◇  Modelagem 3D'); cv.addWidget(self.tabs,1); split.addWidget(center)
        self.tabs.setCurrentIndex(1); self.explorador.hide()
        right=QFrame(); right.setObjectName('panel'); right.setMinimumWidth(250); right.setMaximumWidth(360); rv=QVBoxLayout(right); rv.setContentsMargins(10,10,10,10); rv.addWidget(self._label('J.A.R.V.I.S.')); status=QLabel('● CONECTADO À INTERFACE'); status.setStyleSheet('color:#65e9c4;font:9pt Consolas'); rv.addWidget(status); self.conversa=QTextEdit(); self.conversa.setReadOnly(True); rv.addWidget(self.conversa,1)
        self.entrada=QLineEdit(); self.entrada.setPlaceholderText('Peça qualquer coisa...'); self.entrada.returnPressed.connect(self._send); rv.addWidget(self.entrada); send=QPushButton('Enviar pedido  ➤'); send.clicked.connect(self._send); rv.addWidget(send); split.addWidget(right); split.setSizes([235,930,300]); outer.addWidget(split,1); self.setStatusBar(QStatusBar())
    @staticmethod
    def _label(t): x=QLabel(t); x.setObjectName('eyebrow'); return x
    def _scene_path(self): return self.workspace/'.eh_scene.json'
    def _mostrar_explodido(self,ativo):
        self.viewport.explodido=.8 if ativo else 0
        self.viewport.update()
        self.statusBar().showMessage('Vista explodida ativa.' if ativo else 'Montagem original exibida.')

    def _enquadrar(self):
        self.viewport.yaw,self.viewport.pitch=28,-18
        raio=max((max(abs(v) for v in o['pos'])+max(o['scale']) for o in self.viewport.objects),default=1)
        self.viewport.zoom=max(.3,min(3,2.2/max(raio,.1)))
        self.viewport.update()
    def _load_scene(self):
        try: items=json.loads(self._scene_path().read_text(encoding='utf-8')); self.viewport.load_scene(items); self._refresh_objects()
        except (OSError,ValueError,TypeError):
            self.viewport.load_scene([])
            self.viewport.add_object('Cubo', 'Cubo de referência')
            self._refresh_objects()
            self._save_scene()
    def _save_scene(self):
        try: self._scene_path().write_text(json.dumps(self.viewport.objects,ensure_ascii=False,indent=2),encoding='utf-8')
        except OSError as exc: self.statusBar().showMessage(f'Falha ao salvar cena: {exc}')
    def _scene_changed(self): self._revisao+=1; self._refresh_objects(); self._save_scene()
    def _refresh_objects(self):
        current=self.viewport.selected; self.object_select.blockSignals(True); self.object_select.clear(); self.object_select.addItems([o['name'] for o in self.viewport.objects]); self.object_select.setCurrentIndex(current); self.object_select.blockSignals(False)
        self._atualizar_propriedades()
    def _atualizar_propriedades(self):
        if self.viewport.selected < 0 or self.viewport.selected >= len(self.viewport.objects):
            self.propriedades.setText('Nenhum objeto selecionado'); return
        o=self.viewport.objects[self.viewport.selected]
        dimensoes=o.get('dimensoes')
        medidas=' × '.join(f'{v:.3g}' for v in dimensoes) if dimensoes else 'primitiva normalizada'
        self.propriedades.setText(f"{o.get('name','Objeto')}  |  Dimensões originais: {medidas}  |  Rotação: {o['rot']}")
    def _atualizar_telemetria(self):
        if not self.isVisible(): return
        avisos=verificar_cena(self.viewport.objects)
        self.estado_cena.setText('Cena: '+('; '.join(avisos[:3]) if avisos else
                                  f'{len(self.viewport.objects)} componentes com medidas dentro dos limites.'))
        try:
            import psutil
            self.telemetria.setText(f"CPU {psutil.cpu_percent():.0f}%  |  RAM {psutil.virtual_memory().percent:.0f}%")
        except (ImportError, OSError):
            self.telemetria.setText('Telemetria local indisponível')
    def showEvent(self, evento):
        super().showEvent(evento)
        self._atualizar_telemetria(); self.timer_dados.start()
    def hideEvent(self, evento):
        self.timer_dados.stop()
        self.timer_simulacao.stop(); self._simulando=False
        self.timer_visao.stop(); self._monitor_visual=False
        super().hideEvent(evento)
    def _select_object(self,i):
        if i>=0: self.viewport.selected=i; self.viewport.update(); self._atualizar_propriedades()
    def _set_mode(self,m): self.viewport.mode=m; self.viewport.update(); self.statusBar().showMessage(f'Modo de transformação: {m}')
    def _add_kind(self,kind,name=None):
        self._guardar_historico()
        self.viewport.add_object(kind,name); self.tabs.setCurrentIndex(1); self.statusBar().showMessage(f'{kind} adicionado à cena e salvo.')
    def _add_dialog(self):
        kind,ok=QInputDialog.getItem(self,'Adicionar objeto','Tipo de objeto:', ['Cubo','Esfera','Cilindro','Cone'],0,False)
        if ok: self._add_kind(kind)
    def _importar_modelo(self):
        caminho, _ = QFileDialog.getOpenFileName(self, 'Importar modelo 3D', str(self.workspace),
                                                'Modelos 3D (*.obj *.stl)')
        if caminho:
            try:
                from core.modelos_3d import importar
                self.adicionar_malha(importar(caminho))
            except (OSError, ValueError, OverflowError) as erro:
                QMessageBox.warning(self, 'Importação', str(erro))

    def adicionar_malha(self, malha):
        self._guardar_historico()
        self.viewport.objects.append(malha)
        self.viewport.selected = len(self.viewport.objects) - 1
        self.tabs.setCurrentIndex(1)
        self.viewport.update()
        self._scene_changed()

    def _abrir_gltf(self):
        caminho,_=QFileDialog.getOpenFileName(self,'Abrir modelo glTF',str(self.workspace),'glTF / GLB (*.gltf *.glb)')
        if caminho: self._carregar_gltf(caminho)

    def _grupo_atual(self):
        i=self.viewport.selected
        if 0<=i<len(self.viewport.objects): return self.viewport.objects[i].get('grupo')
        return None

    def _mover_grupo(self):
        grupo=self._grupo_atual()
        if not grupo:
            self.statusBar().showMessage('Selecione uma peça de um modelo importado.'); return
        eixo,ok=QInputDialog.getItem(self,'Mover modelo','Eixo',['X','Y','Z'],0,False)
        if not ok: return
        delta,ok=QInputDialog.getDouble(self,'Mover modelo','Deslocamento na bancada:',0, -10,10,2)
        if not ok: return
        self._guardar_historico()
        for obj in self.viewport.objects:
            if obj.get('grupo')==grupo: obj['pos'][('X','Y','Z').index(eixo)]+=delta
        self.viewport.update(); self._scene_changed()

    def _remover_grupo(self):
        grupo=self._grupo_atual()
        if not grupo:
            self.statusBar().showMessage('Selecione um modelo agrupado.'); return
        if QMessageBox.question(self,'Remover modelo',f'Remover todas as peças de {grupo}?')!=QMessageBox.StandardButton.Yes: return
        self._guardar_historico()
        self.viewport.objects[:]=[o for o in self.viewport.objects if o.get('grupo')!=grupo]
        self.viewport.selected=0 if self.viewport.objects else -1
        self.viewport.update(); self._scene_changed()

    def _avaliar_proposta(self):
        i=self.viewport.selected
        if not 0<=i<len(self.viewport.objects): return
        eixo,ok=QInputDialog.getItem(self,'Avaliar alteração','Eixo do deslocamento',['X','Y','Z','Remover'],0,False)
        if not ok: return
        obj=self.viewport.objects[i]
        from core.catalogo_3d import avaliar_alteracao
        if eixo=='Remover': aviso=avaliar_alteracao(self.viewport.objects,i,remover=True)
        else:
            delta,ok=QInputDialog.getDouble(self,'Avaliar alteração','Deslocamento proposto:',0,-10,10,2)
            if not ok: return
            pos=obj['pos'][:]; pos[('X','Y','Z').index(eixo)]+=delta
            aviso=avaliar_alteracao(self.viewport.objects,i,novas_pos=pos)
        self.exibir_mensagem('JARVIS',aviso)
        QMessageBox.information(self,'Avaliação da proposta',aviso)

    def _carregar_gltf(self,caminho):
        try:
            from core.catalogo_3d import importar_gltf
            partes=importar_gltf(caminho)
            self._guardar_historico()
            self.viewport.objects.extend(partes)
            self.viewport.selected=len(self.viewport.objects)-len(partes)
            self.tabs.setCurrentIndex(1); self.viewport.update(); self._scene_changed()
            self.statusBar().showMessage(f'Modelo real importado com {len(partes)} partes de malha.')
        except (OSError,ValueError,KeyError,IndexError,TypeError,ImportError) as erro:
            QMessageBox.warning(self,'Importação glTF',str(erro))

    def _buscar_reais(self,termo=None):
        if not termo:
            termo,ok=QInputDialog.getText(self,'Poly Haven',
                'Busque em inglês, por exemplo car, airplane, engine, motorcycle ou chair:')
            if not ok or not termo.strip(): return
        self.statusBar().showMessage('Consultando Poly Haven…')
        def trabalhar():
            try:
                from core.catalogo_3d import pesquisar, traduzir_busca
                encontrados=pesquisar(termo.strip())
                if not encontrados:
                    from config import MODELO_IA
                    traduzido=traduzir_busca(termo.strip(),MODELO_IA)
                    if traduzido and traduzido.lower()!=termo.strip().lower():
                        encontrados=pesquisar(traduzido)
                self.catalogo_pronto.emit(('lista',encontrados,None))
            except Exception as erro:
                self.catalogo_pronto.emit(('erro',str(erro),None))
        Thread(target=trabalhar,daemon=True).start()

    def buscar_objeto_real(self,pedido):
        from core.catalogo_3d import termo_catalogo
        termo=termo_catalogo(pedido)
        if not termo: return 'Diga qual modelo deseja buscar.'
        self._buscar_sketchfab(termo)
        return f'Busca de {termo} no Sketchfab solicitada. O catálogo exige uma conta para baixar.'

    def _buscar_sketchfab(self,termo=None):
        import os
        from PySide6.QtWidgets import QLineEdit
        token=self._token_sketchfab or os.environ.get('SKETCHFAB_API_TOKEN','')
        if not token:
            token,ok=QInputDialog.getText(self,'Conta Sketchfab',
                'Cole seu token de acesso Sketchfab. Ele será usado apenas nesta sessão.',
                QLineEdit.EchoMode.Password)
            if not ok or not token.strip():
                self.statusBar().showMessage('Busca cancelada. Poly Haven e arquivos locais continuam disponíveis.')
                return
        self._token_sketchfab=token.strip()
        if not termo:
            termo,ok=QInputDialog.getText(self,'Sketchfab','Nome do objeto:')
            if not ok or not termo.strip(): return
        self.statusBar().showMessage('Consultando modelos disponíveis no Sketchfab…')
        def trabalhar():
            try:
                from core.catalogo_3d import buscar_sketchfab
                self.catalogo_pronto.emit(('sketch_lista',buscar_sketchfab(termo,token),token))
            except Exception as erro:
                self.catalogo_pronto.emit(('erro',str(erro),None))
        Thread(target=trabalhar,daemon=True).start()

    def _receber_catalogo(self,resultado):
        tipo,dados,_=resultado
        if tipo=='erro':
            QMessageBox.warning(self,'Catálogo 3D',dados); return
        if tipo=='arquivo':
            self._carregar_gltf(dados); return
        if tipo=='sketch_lista':
            token=_
            if not dados:
                QMessageBox.information(self,'Sketchfab','Nenhum modelo baixável encontrado.'); return
            nomes=[f"{m['nome']} · {m['autor']} · {m['licenca']}" for m in dados]
            escolha,ok=QInputDialog.getItem(self,'Sketchfab','Escolha um modelo e confira a licença:',nomes,0,False)
            if not ok: return
            modelo=dados[nomes.index(escolha)]
            pasta=self.workspace/'modelos_sketchfab'
            def trabalhar():
                try:
                    from core.catalogo_3d import obter_sketchfab
                    caminho=obter_sketchfab(modelo,token,pasta)
                    self.catalogo_pronto.emit(('arquivo',str(caminho),None))
                except Exception as erro:
                    self.catalogo_pronto.emit(('erro',str(erro),None))
            Thread(target=trabalhar,daemon=True).start()
            return
        if not dados:
            QMessageBox.information(self,'Poly Haven',
                'Nenhum modelo encontrado. Tente outro termo ou importe um glTF local.'); return
        nomes=[f'{nome} ({chave})' for chave,nome in dados]
        escolha,ok=QInputDialog.getItem(self,'Modelos de Poly Haven','Escolha um modelo CC0:',nomes,0,False)
        if not ok: return
        chave=dados[nomes.index(escolha)][0]
        self.statusBar().showMessage('Baixando modelo e arquivos associados…')
        pasta=self.workspace/'modelos_poly_haven'
        def trabalhar():
            try:
                from core.catalogo_3d import obter
                caminho=obter(chave,pasta)
                self.catalogo_pronto.emit(('arquivo',str(caminho),None))
            except Exception as erro:
                self.catalogo_pronto.emit(('erro',str(erro),None))
        Thread(target=trabalhar,daemon=True).start()

    def _guardar_historico(self):
        self._historico.append(deepcopy(self.viewport.objects))
        self._historico=self._historico[-12:]
        self._revisao+=1

    def _configurar_movimento(self):
        i=self.viewport.selected
        if not 0 <= i < len(self.viewport.objects):
            self.statusBar().showMessage('Selecione um componente.')
            return
        obj=self.viewport.objects[i]
        eixo,ok=QInputDialog.getItem(self,'Movimento','Eixo de rotação:', ['X','Y','Z','Parado'],0,False)
        if not ok: return
        velocidade=0
        if eixo!='Parado':
            velocidade,ok=QInputDialog.getDouble(self,'Movimento','Graus por segundo:',30,-360,360,1)
            if not ok: return
        self._guardar_historico()
        obj['movimento']={'eixo':eixo,'velocidade':velocidade}
        self._scene_changed()

    def _alternar_visao(self):
        if self._monitor_visual:
            self._monitor_visual=False; self.timer_visao.stop()
            self.statusBar().showMessage('Visão periódica desligada.')
            return
        alvo,ok=QInputDialog.getItem(self,'Visão periódica','O que analisar a cada 60 segundos?',
                                     ['Engenharia Holográfica','JARVIS','Tela principal'],0,False)
        if not ok: return
        resposta=QMessageBox.question(self,'Visão periódica',
            f'Autorizar a análise de {alvo} pelo Ollama local enquanto a bancada estiver aberta?')
        if resposta!=QMessageBox.StandardButton.Yes: return
        self._alvo_visual=alvo
        self._monitor_visual=True; self.timer_visao.start(); self._analisar_bancada()

    def _analisar_bancada(self):
        if not self._monitor_visual or self._analise_visual_em_curso or not self.isVisible(): return
        from core.visao import codificar_imagem, Visao
        from config import MODELO_IA
        try:
            from PySide6.QtWidgets import QApplication
            if self._alvo_visual=='Tela principal':
                tela=QApplication.primaryScreen()
                if not tela: raise ValueError('Tela indisponível.')
                captura=tela.grabWindow(0)
            elif self._alvo_visual=='JARVIS':
                janela=getattr(self,'janela_jarvis',None)
                if janela is None: raise ValueError('Janela do JARVIS indisponível.')
                captura=janela.grab()
            else:
                captura=self.grab()
            imagem=codificar_imagem(captura.toImage())
        except ValueError as erro:
            self.statusBar().showMessage(str(erro)); return
        self._analise_visual_em_curso=True
        def trabalhar():
            try:
                resultado=Visao(MODELO_IA).analisar_bytes(
                    'Inspecione a interface. Relate problemas visuais visíveis com cautela.',imagem)
            except Exception as erro:
                resultado=f'Análise visual indisponível: {erro}'
            self.visual_pronto.emit(resultado)
        Thread(target=trabalhar,name='jarvis-visao-bancada',daemon=True).start()

    def _receber_visual(self,texto):
        self._analise_visual_em_curso=False
        if self._monitor_visual:
            self.exibir_mensagem('JARVIS',texto)

    def _alternar_simulacao(self):
        self._simulando=not self._simulando
        if self._simulando:
            self.timer_simulacao.start()
            self.statusBar().showMessage('Simulação cinemática ativa. Configure o movimento de cada componente.')
        else:
            self.timer_simulacao.stop(); self._save_scene()
            self.statusBar().showMessage('Simulação parada.')

    def _passo_simulacao(self):
        for obj in self.viewport.objects:
            movimento=obj.get('movimento',{})
            eixo=movimento.get('eixo')
            if eixo in ('X','Y','Z'):
                i=('X','Y','Z').index(eixo)
                obj['rot'][i]=(obj['rot'][i]+float(movimento.get('velocidade',0))*.04)%360
        self.viewport.update()

    def _remover_selecionado(self):
        i=self.viewport.selected
        if not 0 <= i < len(self.viewport.objects):
            self.statusBar().showMessage('Selecione um componente para remover.')
            return
        self._guardar_historico()
        from core.catalogo_3d import avaliar_alteracao
        aviso=avaliar_alteracao(self.viewport.objects,i,remover=True)
        if QMessageBox.question(self,'Avaliar remoção',aviso+'\nRemover mesmo assim?')!=QMessageBox.StandardButton.Yes:
            self._historico.pop()
            return
        nome=self.viewport.objects.pop(i)['name']
        self.viewport.selected=min(i,len(self.viewport.objects)-1)
        self.viewport.update(); self._scene_changed()
        self.statusBar().showMessage(f'{nome} removido. Use Desfazer para recuperar.')

    def _avaliar_modificacao(self,indice):
        from core.catalogo_3d import avaliar_alteracao
        aviso=avaliar_alteracao(self.viewport.objects,indice)
        self.exibir_mensagem('JARVIS',aviso)
        self.statusBar().showMessage(aviso)

    def _desfazer(self):
        if not self._historico:
            self.statusBar().showMessage('Nenhuma alteração disponível para desfazer.')
            return
        self.viewport.load_scene(self._historico.pop())
        self._revisao+=1
        self._scene_changed()
        self.statusBar().showMessage('Alteração desfeita.')

    def _verificar(self):
        objetos=self.viewport.objects
        avisos=verificar_cena(objetos)
        pares=verificar_sobreposicoes(objetos)
        texto=f'{len(objetos)} componentes. '
        texto+=('Problemas de medidas: ' + '; '.join(avisos[:8]) if avisos
                else 'Medidas dentro dos limites da bancada. ')
        if pares:
            texto+=f'{len(pares)} sobreposições aproximadas. Exemplos: '+', '.join(pares[:5])+'. '
        texto+='Sobreposições podem ser encaixes. O funcionamento físico permanece indeterminado sem dados de engenharia.'
        self.exibir_mensagem('JARVIS',texto)
        self.statusBar().showMessage('Verificação da cena concluída.')
        return texto

    def _pedir_montagem(self):
        pedido,ok=QInputDialog.getText(self,'Criar montagem','Descreva o objeto ou a alteração desejada:')
        if ok and pedido.strip(): self._gerar_montagem(pedido.strip())

    def _gerar_montagem(self,pedido):
        if self._gerando:
            self.statusBar().showMessage('Aguarde a montagem em andamento.')
            return
        from config import MODELO_IA
        self._gerando=True
        revisao=self._revisao
        alteracao=normalizar(pedido).startswith(('modifique','altere','melhore'))
        selecionado=self.viewport.selected
        grupo=None
        contexto=None
        if alteracao:
            if not 0 <= selecionado < len(self.viewport.objects):
                self._gerando=False
                self.exibir_mensagem('JARVIS','Selecione um componente da montagem para modificar.')
                return
            atual=self.viewport.objects[selecionado]
            grupo=atual.get('grupo')
            contexto=deepcopy([o for o in self.viewport.objects if o.get('grupo')==grupo] if grupo else [atual])
        self.statusBar().showMessage('Gerando montagem conceitual no modelo local…')
        def trabalhar():
            try:
                nome,partes=gerar_montagem(pedido,MODELO_IA,contexto)
                resultado=(revisao,nome,partes,(grupo,selecionado) if alteracao else None,None)
            except Exception as erro:
                resultado=(revisao,'',[],False,str(erro))
            self.montagem_pronta.emit(resultado)
        Thread(target=trabalhar,name='jarvis-montagem',daemon=True).start()

    def _receber_montagem(self,resultado):
        self._gerando=False
        revisao,nome,partes,alteracao,erro=resultado
        if erro:
            self.exibir_mensagem('JARVIS',f'Não consegui gerar a montagem: {erro}')
            self.statusBar().showMessage('Montagem não alterada.')
            return
        if revisao!=self._revisao:
            self.exibir_mensagem('JARVIS','A cena mudou durante a geração. Repita o pedido para evitar sobrescrever suas alterações.')
            return
        self._guardar_historico()
        if alteracao:
            grupo,indice=alteracao
            if grupo:
                self.viewport.objects[:]=[o for o in self.viewport.objects if o.get('grupo')!=grupo]
            else:
                self.viewport.objects.pop(indice)
        self.viewport.objects.extend(partes)
        self.viewport.selected=len(self.viewport.objects)-len(partes)
        self.tabs.setCurrentIndex(1)
        self.viewport.update(); self._scene_changed()
        self.exibir_mensagem('JARVIS',f'{nome} atualizado com {len(partes)} componentes editáveis. Representação conceitual; confira as medidas antes de usar.')
        self.statusBar().showMessage('Montagem adicionada e salva.')

    def controlar_cena(self, comando):
        s=normalizar(comando)
        from core.comandos_bancada import interpretar, resolver
        acao=interpretar(comando)
        if acao:
            tipo,alvo=acao
            if tipo in ('explodir','montar'):
                self._mostrar_explodido(tipo=='explodir')
                return 'Vista explodida exibida.' if tipo=='explodir' else 'Montagem original exibida.'
            if tipo in ('iniciar','parar'):
                if self._simulando!=(tipo=='iniciar'): self._alternar_simulacao()
                return 'Simulação cinemática ativa.' if self._simulando else 'Simulação parada.'
            if tipo=='avaliar': return self._verificar()
            if tipo=='desfazer':
                self._desfazer(); return 'Histórico de alterações consultado.'
            if tipo=='mostrar_tudo':
                self.viewport.ocultos.clear(); self.viewport.update(); return 'Todos os componentes estão visíveis.'
            nome,fator=alvo if tipo=='escalar' else (alvo,None)
            indices=resolver(self.viewport.objects,nome,self.viewport.selected)
            if not indices: return f'Não encontrei {nome} na bancada.'
            if tipo=='selecionar':
                self.viewport.selected=indices[0]; self._refresh_objects(); self.viewport.update()
                return f'{self.viewport.objects[indices[0]]["name"]} selecionado.'
            if tipo in ('isolar','ocultar'):
                self.viewport.ocultos=(set(range(len(self.viewport.objects)))-set(indices)
                                      if tipo=='isolar' else self.viewport.ocultos|set(indices))
                self.viewport.update(); return 'Visibilidade dos componentes atualizada.'
            self._guardar_historico()
            if tipo=='remover':
                for i in reversed(indices): self.viewport.objects.pop(i)
                self.viewport.selected=min(indices[0],len(self.viewport.objects)-1)
                self.viewport.ocultos.clear()
                resposta=f'{len(indices)} componente(s) removido(s). O efeito físico precisa ser validado.'
            elif tipo=='escalar':
                if not .1<=fator<=5:
                    self._historico.pop(); return 'Use um fator entre 0,1 e 5.'
                for i in indices:
                    o=self.viewport.objects[i]; o['scale']=[max(.05,min(15,v*fator)) for v in o['scale']]
                resposta='Escala alterada. Verifique encaixes, cargas e tolerâncias antes de usar.'
            else:
                self._historico.pop(); return None
            self.viewport.update(); self._scene_changed()
            return resposta
        if s.startswith(('busque modelo real','procure modelo real','importe modelo real',
                         'buscar modelo real','buscar modelos reais')):
            return self.buscar_objeto_real(comando)
        if s.startswith(('crie ','criar ','gere ','monte ','modele ','adicione ','coloque ')) and not re.fullmatch(
            r'(?:crie|criar|gere|adicione|coloque) (?:um |uma )?(?:cubo|esfera|cilindro|cone)',s):
            if not any(t in s for t in ('conceitual','aproximado','simples','maquete')):
                return self.buscar_objeto_real(comando)
        if s in ('iniciar simulacao','coloque em funcionamento','ligue a simulacao','parar simulacao'):
            desejado=s!='parar simulacao'
            if self._simulando!=desejado: self._alternar_simulacao()
            return 'Simulação cinemática ativa.' if desejado else 'Simulação parada.'
        if s.startswith(('verifique a cena','analise a cena','verificar cena','monitorar cena')):
            return self._verificar()
        if s in ('desfazer','desfazer alteracao','desfaca'):
            self._desfazer()
            return 'Histórico de alterações consultado.'
        remover=re.match(r'^(?:remova|remover|retire|apague|exclua)\s*(.*)',s)
        if remover:
            nome=remover.group(1).strip()
            if not nome or nome in ('selecionado','objeto selecionado','componente selecionado'):
                self._remover_selecionado()
                return 'Remoção do componente selecionado solicitada.'
            indices=localizar(self.viewport.objects,nome)
            if not indices: return f'Não encontrei {nome} na cena.'
            self._guardar_historico()
            for i in reversed(indices): self.viewport.objects.pop(i)
            self.viewport.selected=0 if self.viewport.objects else -1
            self.viewport.update(); self._scene_changed()
            return f'{len(indices)} componente(s) removido(s). Você pode desfazer.'
        if s.startswith(('crie ','criar ','gere ','monte ','modele ','adicione ','coloque ',
                         'modifique ','altere ','melhore ')):
            # Formas simples continuam disponíveis pelo caminho rápido abaixo.
            if not re.fullmatch(r'(?:crie|criar|gere|adicione) (?:um |uma )?(?:cubo|esfera|cilindro|cone)',s):
                self._gerar_montagem(comando)
                return 'Estou preparando uma montagem conceitual editável.'
        for kind in ("cubo", "esfera", "cilindro", "cone"):
            if kind in s and any(v in s for v in ("crie", "adicione", "inserir", "gere")):
                self._add_kind(kind.capitalize())
                return f"{kind.capitalize()} adicionado à bancada."
        if any(v in s for v in ('mostrar modelo', 'mostre o modelo', 'modo 3d', 'três dimensões', 'tres dimensoes')):
            self.tabs.setCurrentIndex(1)
            return 'A bancada 3D está aberta.'
        if self.viewport.selected < 0:
            return 'Selecione um objeto na bancada 3D.'
        obj = self.viewport.objects[self.viewport.selected]
        if 'aproxim' in s or 'zoom in' in s:
            self.viewport.zoom = min(3, self.viewport.zoom * 1.2)
        elif 'afast' in s or 'zoom out' in s:
            self.viewport.zoom = max(.3, self.viewport.zoom / 1.2)
        elif 'gir' in s or 'rotac' in s:
            obj['rot'][1] = (obj['rot'][1] + 15) % 360
        elif 'mova' in s or 'mover' in s:
            if 'cima' in s or 'baixo' in s:
                obj['pos'][1] += .3 if 'cima' in s else -.3
            else:
                obj['pos'][0] += -.3 if 'esquerda' in s else .3
        else:
            return None
        self.viewport.update()
        self._scene_changed()
        return 'Visualização atualizada.'
    def _reset_view(self): self.viewport.yaw,self.viewport.pitch,self.viewport.zoom=28,-18,1; self.viewport.update()
    def _set_workspace(self,path):
        path=Path(path).expanduser().resolve()
        if not path.exists() or not path.is_dir(): return
        self._historico.clear(); self._revisao+=1
        self.workspace=path; idx=self.fs_model.setRootPath(str(path)); self.tree.setRootIndex(idx); self.workspace_label.setText(f'WORKSPACE: {path.name}'); self._load_scene()
    def _choose_workspace(self):
        path=QFileDialog.getExistingDirectory(self,'Selecionar pasta de projeto',str(self.workspace))
        if path: self._set_workspace(path)
    def _open_index(self,index):
        path=Path(self.fs_model.filePath(index))
        if path.is_file(): self._open_file(path)
    def _open_file(self,path):
        try: data=path.read_text(encoding='utf-8')
        except (UnicodeDecodeError, OSError) as exc: QMessageBox.warning(self,'Não foi possível abrir',str(exc)); return
        self.current_file=path; self.editor.setPlainText(data); self.file_label.setText(str(path)); self.tabs.setCurrentIndex(0); self.statusBar().showMessage(f'Arquivo aberto: {path.name}')
    def _new_file(self):
        name,ok=QInputDialog.getText(self,'Novo arquivo','Nome do arquivo (ex.: main.py):')
        if not ok or not name.strip(): return
        path=(self.workspace/name.strip()).resolve()
        if self.workspace not in path.parents: QMessageBox.warning(self,'Caminho inválido','Crie o arquivo dentro da pasta de trabalho.'); return
        if path.exists(): QMessageBox.warning(self,'Já existe','Esse arquivo já existe.'); return
        path.parent.mkdir(parents=True,exist_ok=True); path.write_text('',encoding='utf-8'); self._set_workspace(self.workspace); self._open_file(path)
    def _new_folder(self):
        name,ok=QInputDialog.getText(self,'Nova pasta','Nome da pasta:')
        if not ok or not name.strip(): return
        path=(self.workspace/name.strip()).resolve()
        if self.workspace not in path.parents: QMessageBox.warning(self,'Caminho inválido','Crie a pasta dentro da pasta de trabalho.'); return
        path.mkdir(parents=True,exist_ok=True); self._set_workspace(self.workspace)
    def _save_file(self):
        if self.current_file is None:
            path,_=QFileDialog.getSaveFileName(self,'Salvar arquivo',str(self.workspace))
            if not path: return
            self.current_file=Path(path)
        try: self.current_file.write_text(self.editor.toPlainText(),encoding='utf-8'); self.file_label.setText(str(self.current_file)); self.statusBar().showMessage(f'Salvo: {self.current_file.name}'); self._set_workspace(self.workspace)
        except OSError as exc: QMessageBox.critical(self,'Falha ao salvar',str(exc))
    def _local_3d_command(self,text):
        s=text.lower().strip()
        # Só intercepta pedidos explícitos de criação de objetos geométricos suportados.
        if not re.search(r'\b(crie|criar|adicione|adicionar|coloque|colocar|insira|inserir|gere|gerar)\b',s): return False
        found=next((k for k in ('esfera','cilindro','cone','cubo') if re.search(r'\b'+k+r'\b',s)),None)
        if not found: return False
        kind=found.capitalize(); self._add_kind(kind)
        self.exibir_mensagem('J.A.R.V.I.S.',f'{kind} adicionado à bancada 3D. Ele ficará salvo nesta pasta de trabalho mesmo depois de fechar a Engenharia Holográfica.')
        return True
    def _send(self):
        text=self.entrada.text().strip()
        if not text: return
        self.entrada.clear(); self.exibir_mensagem('Você',text)
        resposta=self.controlar_cena(text)
        if resposta is not None:
            self.exibir_mensagem('JARVIS',resposta)
            return
        self.comando_enviado.emit(text)
    def exibir_mensagem(self,autor,texto):
        safe=str(texto).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('\n','<br>'); color='#65e9c4' if str(autor).lower() in {'jarvis','j.a.r.v.i.s.'} else '#70dff5'; self.conversa.append(f'<p style="margin:5px 0"><b style="color:{color}">{autor}:</b> {safe}</p>'); self.conversa.verticalScrollBar().setValue(self.conversa.verticalScrollBar().maximum())
    def keyPressEvent(self,event):
        if event.key()==PySide6.QtCore.Qt.Key.Key_Escape: self.hide(); event.accept(); return
        if event.key()==PySide6.QtCore.Qt.Key.Key_S and event.modifiers() & PySide6.QtCore.Qt.KeyboardModifier.ControlModifier: self._save_file(); event.accept(); return
        super().keyPressEvent(event)
