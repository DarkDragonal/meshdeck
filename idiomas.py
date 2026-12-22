# -*- coding: utf-8 -*-
"""
Traduções do MeshDeck.

Como funciona: a chave é o texto em português; para cada chave há a tradução
nos outros idiomas. Se faltar uma tradução, o programa mostra o texto em português.
Para adicionar um idioma: inclua o código em IDIOMAS e a tradução em cada item de TEXTOS.
"""

IDIOMAS = {
    "pt": "Português (Brasil)",
    "en": "English",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "it": "Italiano",
    "ja": "日本語",
}

# separador decimal e de milhar de cada idioma
SEPARADORES = {"pt": (",", "."), "en": (".", ","), "es": (",", "."), "fr": (",", " "),
               "de": (",", "."), "it": (",", "."), "ja": (".", ",")}
FORMATO_DATA = {"pt": "%d/%m/%Y %H:%M", "en": "%m/%d/%Y %I:%M %p", "es": "%d/%m/%Y %H:%M",
                "fr": "%d/%m/%Y %H:%M", "de": "%d.%m.%Y %H:%M", "it": "%d/%m/%Y %H:%M", "ja": "%Y/%m/%d %H:%M"}
LOCALES_QT = {"pt": "pt_BR", "en": "en_US", "es": "es_ES", "fr": "fr_FR", "de": "de_DE", "it": "it_IT", "ja": "ja_JP"}

_atual = "pt"


def definir(codigo):
    global _atual
    _atual = codigo if codigo in IDIOMAS else "en"


def atual():
    return _atual


def detectar(nome_locale):
    """'pt_BR' -> 'pt'; idioma sem tradução -> 'en'."""
    codigo = (nome_locale or "").split("_")[0].split("-")[0].lower()
    return codigo if codigo in IDIOMAS else "en"


def T(texto, **valores):
    """Traduz o texto (em português) para o idioma atual e preenche os {campos}."""
    if _atual != "pt":
        texto = TEXTOS.get(texto, {}).get(_atual, texto)
    return texto.format(**valores) if valores else texto


#  en / es / fr / de / it / ja
TEXTOS = {
    # ---- versão da loja ----
    "Na versão da Microsoft Store, os arquivos .stl, .3mf, .obj e .ply já aparecem no “Abrir com”.\n\nPara usar o {app} como padrão, na tela que vai abrir procure “{app}” e escolha-o para cada formato.": {
        "en": "In the Microsoft Store version, .stl, .3mf, .obj and .ply files already show up in “Open with”.\n\nTo make {app} the default, find “{app}” in the screen that opens and choose it for each format.",
        "es": "En la versión de Microsoft Store, los archivos .stl, .3mf, .obj y .ply ya aparecen en “Abrir con”.\n\nPara usar {app} como predeterminado, busca “{app}” en la pantalla que se abrirá y elígelo para cada formato.",
        "fr": "Dans la version Microsoft Store, les fichiers .stl, .3mf, .obj et .ply apparaissent déjà dans « Ouvrir avec ».\n\nPour faire de {app} l’application par défaut, cherchez « {app} » dans l’écran qui s’ouvre et choisissez-le pour chaque format.",
        "de": "In der Microsoft-Store-Version erscheinen .stl-, .3mf-, .obj- und .ply-Dateien bereits unter „Öffnen mit“.\n\nUm {app} als Standard festzulegen, suche im sich öffnenden Fenster nach „{app}“ und wähle es für jedes Format.",
        "it": "Nella versione del Microsoft Store, i file .stl, .3mf, .obj e .ply compaiono già in “Apri con”.\n\nPer usare {app} come predefinito, cerca “{app}” nella schermata che si apre e sceglilo per ogni formato.",
        "ja": "Microsoft Store 版では、.stl・.3mf・.obj・.ply ファイルはすでに「プログラムから開く」に表示されます。\n\n{app} を既定にするには、開いた画面で「{app}」を探し、形式ごとに選択してください。"},
    # ---- sobre ----
    "Sobre": {"en": "About", "es": "Acerca de", "fr": "À propos", "de": "Über", "it": "Informazioni", "ja": "情報"},
    "Sobre o {nome}…": {"en": "About {nome}…", "es": "Acerca de {nome}…", "fr": "À propos de {nome}…",
                        "de": "Über {nome}…", "it": "Informazioni su {nome}…", "ja": "{nome} について…"},
    "Sobre o {nome}": {"en": "About {nome}", "es": "Acerca de {nome}", "fr": "À propos de {nome}",
                       "de": "Über {nome}", "it": "Informazioni su {nome}", "ja": "{nome} について"},
    "Versão {v}": {"en": "Version {v}", "es": "Versión {v}", "fr": "Version {v}", "de": "Version {v}",
                   "it": "Versione {v}", "ja": "バージョン {v}"},
    "Criado por {autor}": {"en": "Created by {autor}", "es": "Creado por {autor}", "fr": "Créé par {autor}",
                           "de": "Erstellt von {autor}", "it": "Creato da {autor}", "ja": "作成者: {autor}"},
    "Código-fonte no GitHub": {"en": "Source code on GitHub", "es": "Código fuente en GitHub",
                               "fr": "Code source sur GitHub", "de": "Quellcode auf GitHub",
                               "it": "Codice sorgente su GitHub", "ja": "GitHub のソースコード"},
    "Apoie o projeto no Ko-fi": {"en": "Support the project on Ko-fi", "es": "Apoya el proyecto en Ko-fi",
                                 "fr": "Soutenez le projet sur Ko-fi", "de": "Unterstütze das Projekt auf Ko-fi",
                                 "it": "Sostieni il progetto su Ko-fi", "ja": "Ko-fi でプロジェクトを支援"},
    "Programa gratuito e de código aberto, sob a licença MIT.": {
        "en": "Free and open-source software, under the MIT license.",
        "es": "Programa gratuito y de código abierto, bajo la licencia MIT.",
        "fr": "Logiciel gratuit et open source, sous licence MIT.",
        "de": "Kostenlose Open-Source-Software unter der MIT-Lizenz.",
        "it": "Programma gratuito e open source, con licenza MIT.",
        "ja": "MIT ライセンスの無料オープンソースソフトウェアです。"},
    # ---- programa e páginas ----
    "Visualizador": {
        "en": "Viewer", "es": "Visor", "fr": "Visionneuse", "de": "Ansicht", "it": "Visualizzatore", "ja": "ビューア"},
    "Biblioteca": {
        "en": "Library", "es": "Biblioteca", "fr": "Bibliothèque", "de": "Bibliothek", "it": "Libreria", "ja": "ライブラリ"},
    "Objeto": {
        "en": "Object", "es": "Objeto", "fr": "Objet", "de": "Objekt", "it": "Oggetto", "ja": "オブジェクト"},
    "Configurações": {
        "en": "Settings", "es": "Configuración", "fr": "Paramètres", "de": "Einstellungen", "it": "Impostazioni", "ja": "設定"},

    # ---- ferramentas e vistas ----
    "Mover": {"en": "Move", "es": "Mover", "fr": "Déplacer", "de": "Verschieben", "it": "Sposta", "ja": "移動"},
    "Rotacionar": {"en": "Rotate", "es": "Rotar", "fr": "Pivoter", "de": "Drehen", "it": "Ruota", "ja": "回転"},
    "Escalar": {"en": "Scale", "es": "Escalar", "fr": "Redimensionner", "de": "Skalieren", "it": "Scala", "ja": "拡大縮小"},
    "Medir distância": {
        "en": "Measure distance", "es": "Medir distancia", "fr": "Mesurer la distance",
        "de": "Abstand messen", "it": "Misura distanza", "ja": "距離を測定"},
    "{ferramenta}   ·   Esc para sair": {
        "en": "{ferramenta}   ·   Esc to exit", "es": "{ferramenta}   ·   Esc para salir",
        "fr": "{ferramenta}   ·   Échap pour quitter", "de": "{ferramenta}   ·   Esc zum Beenden",
        "it": "{ferramenta}   ·   Esc per uscire", "ja": "{ferramenta}   ·   Escで終了"},
    "Arraste um modelo 3D para cá\n(.stl  .3mf  .obj  .ply  .zip)\nou use  “Abrir…”": {
        "en": "Drag a 3D model here\n(.stl  .3mf  .obj  .ply  .zip)\nor use  “Open…”",
        "es": "Arrastra un modelo 3D aquí\n(.stl  .3mf  .obj  .ply  .zip)\no usa  “Abrir…”",
        "fr": "Glissez un modèle 3D ici\n(.stl  .3mf  .obj  .ply  .zip)\nou utilisez  « Ouvrir… »",
        "de": "3D-Modell hierher ziehen\n(.stl  .3mf  .obj  .ply  .zip)\noder  „Öffnen…“ verwenden",
        "it": "Trascina qui un modello 3D\n(.stl  .3mf  .obj  .ply  .zip)\noppure usa  “Apri…”",
        "ja": "ここに3Dモデルをドラッグ\n(.stl  .3mf  .obj  .ply  .zip)\nまたは「開く…」を使用"},
    "Iso": {"en": "Iso", "es": "Iso", "fr": "Iso", "de": "Iso", "it": "Iso", "ja": "等角"},
    "Frente": {"en": "Front", "es": "Frente", "fr": "Face", "de": "Vorne", "it": "Fronte", "ja": "正面"},
    "Topo": {"en": "Top", "es": "Superior", "fr": "Dessus", "de": "Oben", "it": "Alto", "ja": "上面"},
    "Lado": {"en": "Side", "es": "Lateral", "fr": "Côté", "de": "Seite", "it": "Lato", "ja": "側面"},
    "Trás": {"en": "Back", "es": "Atrás", "fr": "Arrière", "de": "Hinten", "it": "Retro", "ja": "背面"},
    "Vista isométrica": {"en": "Isometric view", "es": "Vista isométrica", "fr": "Vue isométrique",
                         "de": "Isometrische Ansicht", "it": "Vista isometrica", "ja": "等角ビュー"},
    "Vista frontal": {"en": "Front view", "es": "Vista frontal", "fr": "Vue de face",
                      "de": "Vorderansicht", "it": "Vista frontale", "ja": "正面ビュー"},
    "Vista superior": {"en": "Top view", "es": "Vista superior", "fr": "Vue de dessus",
                       "de": "Draufsicht", "it": "Vista dall'alto", "ja": "上面ビュー"},
    "Vista lateral": {"en": "Side view", "es": "Vista lateral", "fr": "Vue de côté",
                      "de": "Seitenansicht", "it": "Vista laterale", "ja": "側面ビュー"},
    "Vista traseira": {"en": "Back view", "es": "Vista trasera", "fr": "Vue arrière",
                       "de": "Rückansicht", "it": "Vista posteriore", "ja": "背面ビュー"},
    "Ajustar à tela (F ou duplo clique)": {
        "en": "Fit to screen (F or double-click)", "es": "Ajustar a la pantalla (F o doble clic)",
        "fr": "Ajuster à l'écran (F ou double-clic)", "de": "An Bildschirm anpassen (F oder Doppelklick)",
        "it": "Adatta allo schermo (F o doppio clic)", "ja": "画面に合わせる (F またはダブルクリック)"},
    "Distância: {d} mm     ΔX {x}  ·  ΔY {y}  ·  ΔZ {z} mm": {
        "en": "Distance: {d} mm     ΔX {x}  ·  ΔY {y}  ·  ΔZ {z} mm",
        "es": "Distancia: {d} mm     ΔX {x}  ·  ΔY {y}  ·  ΔZ {z} mm",
        "fr": "Distance : {d} mm     ΔX {x}  ·  ΔY {y}  ·  ΔZ {z} mm",
        "de": "Abstand: {d} mm     ΔX {x}  ·  ΔY {y}  ·  ΔZ {z} mm",
        "it": "Distanza: {d} mm     ΔX {x}  ·  ΔY {y}  ·  ΔZ {z} mm",
        "ja": "距離: {d} mm     ΔX {x}  ·  ΔY {y}  ·  ΔZ {z} mm"},
    "Selecione o primeiro ponto no objeto": {
        "en": "Select the first point on the object", "es": "Selecciona el primer punto en el objeto",
        "fr": "Sélectionnez le premier point sur l'objet", "de": "Ersten Punkt auf dem Objekt wählen",
        "it": "Seleziona il primo punto sull'oggetto", "ja": "オブジェクト上の最初の点を選択"},
    "Selecione o segundo ponto": {
        "en": "Select the second point", "es": "Selecciona el segundo punto", "fr": "Sélectionnez le second point",
        "de": "Zweiten Punkt wählen", "it": "Seleziona il secondo punto", "ja": "2番目の点を選択"},

    # ---- barra de status ----
    "Botão esquerdo: orbitar   ·   Botão direito: menu (arrastar: deslocar)   ·   Roda: zoom   ·   "
    "F: ajustar à tela   ·   Ctrl+Z / Ctrl+Y: desfazer / refazer": {
        "en": "Left button: orbit   ·   Right button: menu (drag: pan)   ·   Wheel: zoom   ·   "
              "F: fit to screen   ·   Ctrl+Z / Ctrl+Y: undo / redo",
        "es": "Botón izquierdo: orbitar   ·   Botón derecho: menú (arrastrar: desplazar)   ·   Rueda: zoom   ·   "
              "F: ajustar a la pantalla   ·   Ctrl+Z / Ctrl+Y: deshacer / rehacer",
        "fr": "Bouton gauche : orbite   ·   Bouton droit : menu (glisser : déplacer la vue)   ·   Molette : zoom   ·   "
              "F : ajuster à l'écran   ·   Ctrl+Z / Ctrl+Y : annuler / rétablir",
        "de": "Linke Taste: Orbit   ·   Rechte Taste: Menü (Ziehen: Verschieben)   ·   Mausrad: Zoom   ·   "
              "F: an Bildschirm anpassen   ·   Strg+Z / Strg+Y: Rückgängig / Wiederholen",
        "it": "Tasto sinistro: orbita   ·   Tasto destro: menu (trascina: sposta vista)   ·   Rotella: zoom   ·   "
              "F: adatta allo schermo   ·   Ctrl+Z / Ctrl+Y: annulla / ripeti",
        "ja": "左ボタン: 回転   ·   右ボタン: メニュー (ドラッグ: パン)   ·   ホイール: ズーム   ·   "
              "F: 画面に合わせる   ·   Ctrl+Z / Ctrl+Y: 元に戻す / やり直し"},

    # ---- arquivo ----
    "Nenhum arquivo aberto": {
        "en": "No file open", "es": "Ningún archivo abierto", "fr": "Aucun fichier ouvert",
        "de": "Keine Datei geöffnet", "it": "Nessun file aperto", "ja": "ファイルが開かれていません"},
    "Abrir": {"en": "Open", "es": "Abrir", "fr": "Ouvrir", "de": "Öffnen", "it": "Apri", "ja": "開く"},
    "Abrir…": {"en": "Open…", "es": "Abrir…", "fr": "Ouvrir…", "de": "Öffnen…", "it": "Apri…", "ja": "開く…"},
    "Importar…": {"en": "Import…", "es": "Importar…", "fr": "Importer…", "de": "Importieren…", "it": "Importa…",
                  "ja": "インポート…"},
    "Exportar STL…": {"en": "Export STL…", "es": "Exportar STL…", "fr": "Exporter en STL…", "de": "STL exportieren…",
                      "it": "Esporta STL…", "ja": "STLをエクスポート…"},
    "Exportar STL": {"en": "Export STL", "es": "Exportar STL", "fr": "Exporter en STL", "de": "STL exportieren",
                     "it": "Esporta STL", "ja": "STLをエクスポート"},
    "Abrir modelos, substituindo os da mesa (Ctrl+O)": {
        "en": "Open models, replacing those on the bed (Ctrl+O)",
        "es": "Abrir modelos, reemplazando los de la cama (Ctrl+O)",
        "fr": "Ouvrir des modèles en remplaçant ceux du plateau (Ctrl+O)",
        "de": "Modelle öffnen und die auf dem Druckbett ersetzen (Strg+O)",
        "it": "Apri modelli, sostituendo quelli sul piatto (Ctrl+O)",
        "ja": "モデルを開く (ベッド上のモデルを置き換え) (Ctrl+O)"},
    "Adicionar modelos à mesa, mantendo os atuais (Ctrl+I)": {
        "en": "Add models to the bed, keeping the current ones (Ctrl+I)",
        "es": "Añadir modelos a la cama, manteniendo los actuales (Ctrl+I)",
        "fr": "Ajouter des modèles au plateau en gardant les actuels (Ctrl+I)",
        "de": "Modelle zum Druckbett hinzufügen, vorhandene bleiben (Strg+I)",
        "it": "Aggiungi modelli al piatto mantenendo quelli attuali (Ctrl+I)",
        "ja": "現在のモデルを残したままベッドに追加 (Ctrl+I)"},
    "Salvar os objetos da mesa como STL (Ctrl+E)": {
        "en": "Save the objects on the bed as STL (Ctrl+E)", "es": "Guardar los objetos de la cama como STL (Ctrl+E)",
        "fr": "Enregistrer les objets du plateau en STL (Ctrl+E)", "de": "Objekte auf dem Druckbett als STL speichern (Strg+E)",
        "it": "Salva gli oggetti sul piatto come STL (Ctrl+E)", "ja": "ベッド上のオブジェクトをSTLとして保存 (Ctrl+E)"},
    "Importar para a mesa": {
        "en": "Import to bed", "es": "Importar a la cama", "fr": "Importer sur le plateau", "de": "Zum Druckbett importieren",
        "it": "Importa sul piatto", "ja": "ベッドにインポート"},
    "Modelos 3D": {"en": "3D models", "es": "Modelos 3D", "fr": "Modèles 3D", "de": "3D-Modelle", "it": "Modelli 3D",
                   "ja": "3Dモデル"},
    "Todos os arquivos": {"en": "All files", "es": "Todos los archivos", "fr": "Tous les fichiers", "de": "Alle Dateien",
                          "it": "Tutti i file", "ja": "すべてのファイル"},
    "Arquivos STL": {"en": "STL files", "es": "Archivos STL", "fr": "Fichiers STL", "de": "STL-Dateien",
                     "it": "File STL", "ja": "STLファイル"},
    "Imagem PNG": {"en": "PNG image", "es": "Imagen PNG", "fr": "Image PNG", "de": "PNG-Bild", "it": "Immagine PNG",
                   "ja": "PNG画像"},

    # ---- aba Objeto ----
    "Objetos na mesa": {
        "en": "Objects on bed", "es": "Objetos en la cama", "fr": "Objets sur le plateau", "de": "Objekte auf dem Druckbett",
        "it": "Oggetti sul piatto", "ja": "ベッド上のオブジェクト"},
    "Remover": {"en": "Remove", "es": "Quitar", "fr": "Retirer", "de": "Entfernen", "it": "Rimuovi", "ja": "削除"},
    "Remover o objeto selecionado (Delete)": {
        "en": "Remove the selected object (Delete)", "es": "Quitar el objeto seleccionado (Supr)",
        "fr": "Retirer l'objet sélectionné (Suppr)", "de": "Ausgewähltes Objekt entfernen (Entf)",
        "it": "Rimuovi l'oggetto selezionato (Canc)", "ja": "選択したオブジェクトを削除 (Delete)"},
    "Organizar": {"en": "Arrange", "es": "Organizar", "fr": "Organiser", "de": "Anordnen", "it": "Disponi", "ja": "整列"},
    "Distribuir os objetos na mesa automaticamente": {
        "en": "Arrange the objects on the bed automatically", "es": "Distribuir los objetos en la cama automáticamente",
        "fr": "Répartir automatiquement les objets sur le plateau", "de": "Objekte automatisch auf dem Druckbett anordnen",
        "it": "Disponi automaticamente gli oggetti sul piatto", "ja": "ベッド上のオブジェクトを自動配置"},
    "Posição": {"en": "Position", "es": "Posición", "fr": "Position", "de": "Position", "it": "Posizione", "ja": "位置"},
    "Posição do centro do objeto na mesa": {
        "en": "Position of the object's center on the bed", "es": "Posición del centro del objeto en la cama",
        "fr": "Position du centre de l'objet sur le plateau", "de": "Position der Objektmitte auf dem Druckbett",
        "it": "Posizione del centro dell'oggetto sul piatto", "ja": "ベッド上のオブジェクト中心の位置"},
    "Centralizar na mesa": {
        "en": "Center on bed", "es": "Centrar en la cama", "fr": "Centrer sur le plateau", "de": "Auf dem Druckbett zentrieren",
        "it": "Centra sul piatto", "ja": "ベッドの中央に配置"},
    "Dimensões": {"en": "Dimensions", "es": "Dimensiones", "fr": "Dimensions", "de": "Abmessungen", "it": "Dimensioni",
                  "ja": "寸法"},
    "Escala em relação ao tamanho original": {
        "en": "Scale relative to the original size", "es": "Escala respecto al tamaño original",
        "fr": "Échelle par rapport à la taille d'origine", "de": "Skalierung relativ zur Originalgröße",
        "it": "Scala rispetto alla dimensione originale", "ja": "元のサイズに対する倍率"},
    "Escala uniforme": {"en": "Uniform scale", "es": "Escala uniforme", "fr": "Échelle uniforme", "de": "Gleichmäßig skalieren",
                        "it": "Scala uniforme", "ja": "均等スケール"},
    "Mantém a proporção entre X, Y e Z ao redimensionar": {
        "en": "Keeps the X, Y and Z proportions when resizing", "es": "Mantiene la proporción entre X, Y y Z al redimensionar",
        "fr": "Conserve les proportions entre X, Y et Z lors du redimensionnement",
        "de": "Behält das Verhältnis von X, Y und Z beim Skalieren bei",
        "it": "Mantiene le proporzioni tra X, Y e Z durante il ridimensionamento", "ja": "サイズ変更時にX・Y・Zの比率を保持"},
    "Escala uniforme: {p}%": {
        "en": "Uniform scale: {p}%", "es": "Escala uniforme: {p}%", "fr": "Échelle uniforme : {p} %",
        "de": "Gleichmäßige Skalierung: {p} %", "it": "Scala uniforme: {p}%", "ja": "均等スケール: {p}%"},
    "Escala:  X {x}%  ·  Y {y}%  ·  Z {z}%": {
        "en": "Scale:  X {x}%  ·  Y {y}%  ·  Z {z}%", "es": "Escala:  X {x}%  ·  Y {y}%  ·  Z {z}%",
        "fr": "Échelle :  X {x} %  ·  Y {y} %  ·  Z {z} %", "de": "Skalierung:  X {x} %  ·  Y {y} %  ·  Z {z} %",
        "it": "Scala:  X {x}%  ·  Y {y}%  ·  Z {z}%", "ja": "スケール:  X {x}%  ·  Y {y}%  ·  Z {z}%"},
    "Rotação 90°": {"en": "Rotate 90°", "es": "Rotación 90°", "fr": "Rotation 90°", "de": "90°-Drehung",
                    "it": "Rotazione 90°", "ja": "90°回転"},
    "Para rotação livre, use Rotacionar (R) no menu do botão direito.": {
        "en": "For free rotation, use Rotate (R) in the right-click menu.",
        "es": "Para rotación libre, usa Rotar (R) en el menú del botón derecho.",
        "fr": "Pour une rotation libre, utilisez Pivoter (R) dans le menu du clic droit.",
        "de": "Für freie Drehung „Drehen“ (R) im Rechtsklick-Menü verwenden.",
        "it": "Per la rotazione libera usa Ruota (R) nel menu del tasto destro.",
        "ja": "自由回転は右クリックメニューの「回転」(R) を使用してください。"},
    "Redefinir transformações": {
        "en": "Reset transformations", "es": "Restablecer transformaciones", "fr": "Réinitialiser les transformations",
        "de": "Transformationen zurücksetzen", "it": "Reimposta trasformazioni", "ja": "変形をリセット"},
    "Restaura tamanho e rotação originais do objeto selecionado": {
        "en": "Restores the original size and rotation of the selected object",
        "es": "Restaura el tamaño y la rotación originales del objeto seleccionado",
        "fr": "Rétablit la taille et la rotation d'origine de l'objet sélectionné",
        "de": "Stellt Originalgröße und -drehung des ausgewählten Objekts wieder her",
        "it": "Ripristina dimensione e rotazione originali dell'oggetto selezionato",
        "ja": "選択したオブジェクトのサイズと回転を元に戻す"},
    "⚠ Objeto fora da área de impressão": {
        "en": "⚠ Object outside the print area", "es": "⚠ Objeto fuera del área de impresión",
        "fr": "⚠ Objet hors de la zone d'impression", "de": "⚠ Objekt außerhalb des Druckbereichs",
        "it": "⚠ Oggetto fuori dall'area di stampa", "ja": "⚠ オブジェクトが造形範囲外です"},
    "⚠ Há objetos fora da área de impressão": {
        "en": "⚠ Some objects are outside the print area", "es": "⚠ Hay objetos fuera del área de impresión",
        "fr": "⚠ Des objets sont hors de la zone d'impression", "de": "⚠ Einige Objekte liegen außerhalb des Druckbereichs",
        "it": "⚠ Alcuni oggetti sono fuori dall'area di stampa", "ja": "⚠ 造形範囲外のオブジェクトがあります"},
    "Objetos na mesa: {n}": {
        "en": "Objects on bed: {n}", "es": "Objetos en la cama: {n}", "fr": "Objets sur le plateau : {n}",
        "de": "Objekte auf dem Druckbett: {n}", "it": "Oggetti sul piatto: {n}", "ja": "ベッド上のオブジェクト: {n}"},
    "Objetos: {n}": {"en": "Objects: {n}", "es": "Objetos: {n}", "fr": "Objets : {n}", "de": "Objekte: {n}",
                     "it": "Oggetti: {n}", "ja": "オブジェクト: {n}"},

    # ---- aba Configurações ----
    "Exibição": {"en": "Display", "es": "Visualización", "fr": "Affichage", "de": "Anzeige", "it": "Visualizzazione",
                 "ja": "表示"},
    "Modo de renderização": {"en": "Render mode", "es": "Modo de renderizado", "fr": "Mode de rendu",
                             "de": "Darstellungsmodus", "it": "Modalità di rendering", "ja": "表示モード"},
    "Sólido": {"en": "Solid", "es": "Sólido", "fr": "Solide", "de": "Massiv", "it": "Solido", "ja": "ソリッド"},
    "Wireframe": {"en": "Wireframe", "es": "Alambre", "fr": "Filaire", "de": "Drahtgitter", "it": "Wireframe",
                  "ja": "ワイヤーフレーム"},
    "Sólido + wireframe": {"en": "Solid + wireframe", "es": "Sólido + alambre", "fr": "Solide + filaire",
                           "de": "Massiv + Drahtgitter", "it": "Solido + wireframe", "ja": "ソリッド + ワイヤーフレーム"},
    "Cor do objeto": {"en": "Object color", "es": "Color del objeto", "fr": "Couleur de l'objet", "de": "Objektfarbe",
                      "it": "Colore dell'oggetto", "ja": "オブジェクトの色"},
    "Exibir mesa": {"en": "Show bed", "es": "Mostrar cama", "fr": "Afficher le plateau", "de": "Druckbett anzeigen",
                    "it": "Mostra piatto", "ja": "ベッドを表示"},
    "Volume de impressão": {"en": "Build volume", "es": "Volumen de impresión", "fr": "Volume d'impression",
                            "de": "Bauraum", "it": "Volume di stampa", "ja": "造形サイズ"},
    "Largura (X)": {"en": "Width (X)", "es": "Ancho (X)", "fr": "Largeur (X)", "de": "Breite (X)", "it": "Larghezza (X)",
                    "ja": "幅 (X)"},
    "Profundidade (Y)": {"en": "Depth (Y)", "es": "Profundidad (Y)", "fr": "Profondeur (Y)", "de": "Tiefe (Y)",
                         "it": "Profondità (Y)", "ja": "奥行き (Y)"},
    "Altura (Z)": {"en": "Height (Z)", "es": "Altura (Z)", "fr": "Hauteur (Z)", "de": "Höhe (Z)", "it": "Altezza (Z)",
                   "ja": "高さ (Z)"},
    "Idioma": {"en": "Language", "es": "Idioma", "fr": "Langue", "de": "Sprache", "it": "Lingua", "ja": "言語"},
    "O novo idioma será aplicado quando o programa for reiniciado.": {
        "en": "The new language will be applied when the program restarts.",
        "es": "El nuevo idioma se aplicará al reiniciar el programa.",
        "fr": "La nouvelle langue sera appliquée au redémarrage du programme.",
        "de": "Die neue Sprache wird nach einem Neustart des Programms übernommen.",
        "it": "La nuova lingua verrà applicata al riavvio del programma.",
        "ja": "新しい言語はプログラムの再起動後に適用されます。"},
    "Reiniciar agora": {"en": "Restart now", "es": "Reiniciar ahora", "fr": "Redémarrer maintenant",
                        "de": "Jetzt neu starten", "it": "Riavvia ora", "ja": "今すぐ再起動"},
    "Depois": {"en": "Later", "es": "Más tarde", "fr": "Plus tard", "de": "Später", "it": "Più tardi", "ja": "後で"},
    "Definir como visualizador padrão": {
        "en": "Set as default viewer", "es": "Establecer como visor predeterminado",
        "fr": "Définir comme visionneuse par défaut", "de": "Als Standard-Viewer festlegen",
        "it": "Imposta come visualizzatore predefinito", "ja": "既定のビューアに設定"},
    "Faz os arquivos .stl, .3mf, .obj e .ply abrirem neste programa com dois cliques.": {
        "en": "Makes .stl, .3mf, .obj and .ply files open in this program with a double-click.",
        "es": "Hace que los archivos .stl, .3mf, .obj y .ply se abran en este programa con doble clic.",
        "fr": "Ouvre les fichiers .stl, .3mf, .obj et .ply dans ce programme par double-clic.",
        "de": ".stl-, .3mf-, .obj- und .ply-Dateien per Doppelklick in diesem Programm öffnen.",
        "it": "Fa aprire i file .stl, .3mf, .obj e .ply in questo programma con un doppio clic.",
        "ja": ".stl / .3mf / .obj / .ply ファイルをダブルクリックでこのプログラムで開きます。"},
    "Esta opção só está disponível no Windows.": {
        "en": "This option is only available on Windows.", "es": "Esta opción solo está disponible en Windows.",
        "fr": "Cette option n'est disponible que sous Windows.", "de": "Diese Option ist nur unter Windows verfügbar.",
        "it": "Questa opzione è disponibile solo su Windows.", "ja": "このオプションはWindowsでのみ利用できます。"},
    "Esta opção só funciona na versão .exe do programa.": {
        "en": "This option only works in the .exe version of the program.",
        "es": "Esta opción solo funciona en la versión .exe del programa.",
        "fr": "Cette option ne fonctionne que dans la version .exe du programme.",
        "de": "Diese Option funktioniert nur in der .exe-Version des Programms.",
        "it": "Questa opzione funziona solo nella versione .exe del programma.",
        "ja": "このオプションはプログラムの.exe版でのみ動作します。"},
    "Não foi possível registrar no Windows:": {
        "en": "Could not register with Windows:", "es": "No se pudo registrar en Windows:",
        "fr": "Impossible d'enregistrer dans Windows :", "de": "Registrierung in Windows fehlgeschlagen:",
        "it": "Impossibile registrare in Windows:", "ja": "Windowsに登録できませんでした:"},
    "Pronto! O programa foi registrado no Windows.\n\nNa janela “Abrir com” que vai aparecer, escolha "
    "“{app}” e clique em “Sempre”.\n\nPara os outros formatos (.3mf, .obj, .ply): clique com o botão direito "
    "no arquivo → Abrir com → Escolher outro aplicativo → {app} → Sempre.\n\nSe mudar o programa de pasta, "
    "use esta opção novamente.": {
        "en": "Done! The program has been registered with Windows.\n\nIn the “Open with” window that appears, choose "
              "“{app}” and click “Always”.\n\nFor the other formats (.3mf, .obj, .ply): right-click the file → "
              "Open with → Choose another app → {app} → Always.\n\nIf you move the program to another folder, use "
              "this option again.",
        "es": "¡Listo! El programa se registró en Windows.\n\nEn la ventana “Abrir con” que aparecerá, elige "
              "“{app}” y haz clic en “Siempre”.\n\nPara los demás formatos (.3mf, .obj, .ply): clic derecho en el "
              "archivo → Abrir con → Elegir otra aplicación → {app} → Siempre.\n\nSi mueves el programa a otra "
              "carpeta, usa esta opción de nuevo.",
        "fr": "Terminé ! Le programme a été enregistré dans Windows.\n\nDans la fenêtre « Ouvrir avec » qui va "
              "s'afficher, choisissez « {app} » puis « Toujours ».\n\nPour les autres formats (.3mf, .obj, .ply) : "
              "clic droit sur le fichier → Ouvrir avec → Choisir une autre application → {app} → Toujours.\n\n"
              "Si vous déplacez le programme, utilisez à nouveau cette option.",
        "de": "Fertig! Das Programm wurde in Windows registriert.\n\nWählen Sie im Fenster „Öffnen mit“ "
              "„{app}“ und klicken Sie auf „Immer“.\n\nFür die anderen Formate (.3mf, .obj, .ply): Rechtsklick auf "
              "die Datei → Öffnen mit → Andere App auswählen → {app} → Immer.\n\nWenn Sie das Programm in einen "
              "anderen Ordner verschieben, verwenden Sie diese Option erneut.",
        "it": "Fatto! Il programma è stato registrato in Windows.\n\nNella finestra “Apri con” che comparirà, "
              "scegli “{app}” e fai clic su “Sempre”.\n\nPer gli altri formati (.3mf, .obj, .ply): clic destro sul "
              "file → Apri con → Scegli un'altra app → {app} → Sempre.\n\nSe sposti il programma in un'altra "
              "cartella, usa di nuovo questa opzione.",
        "ja": "完了しました。プログラムをWindowsに登録しました。\n\n表示される「プログラムから開く」で"
              "「{app}」を選び、「常に使う」をクリックしてください。\n\nほかの形式 (.3mf, .obj, .ply) は、"
              "ファイルを右クリック → プログラムから開く → 別のアプリを選択 → {app} → 常に使う。\n\n"
              "プログラムのフォルダーを移動した場合は、もう一度このオプションを使用してください。"},

    # ---- menu do botão direito ----
    "Organizar automaticamente": {
        "en": "Auto-arrange", "es": "Organizar automáticamente", "fr": "Organiser automatiquement",
        "de": "Automatisch anordnen", "it": "Disponi automaticamente", "ja": "自動整列"},
    "Remover objeto": {"en": "Remove object", "es": "Quitar objeto", "fr": "Retirer l'objet", "de": "Objekt entfernen",
                       "it": "Rimuovi oggetto", "ja": "オブジェクトを削除"},
    "Desfazer": {"en": "Undo", "es": "Deshacer", "fr": "Annuler", "de": "Rückgängig", "it": "Annulla", "ja": "元に戻す"},
    "Refazer": {"en": "Redo", "es": "Rehacer", "fr": "Rétablir", "de": "Wiederholen", "it": "Ripeti", "ja": "やり直し"},
    "Salvar captura de tela (PNG)…": {
        "en": "Save screenshot (PNG)…", "es": "Guardar captura de pantalla (PNG)…", "fr": "Enregistrer une capture d'écran (PNG)…",
        "de": "Bildschirmfoto speichern (PNG)…", "it": "Salva screenshot (PNG)…", "ja": "スクリーンショットを保存 (PNG)…"},
    "Salvar captura de tela": {
        "en": "Save screenshot", "es": "Guardar captura de pantalla", "fr": "Enregistrer une capture d'écran",
        "de": "Bildschirmfoto speichern", "it": "Salva screenshot", "ja": "スクリーンショットを保存"},
    "Ação desfeita": {"en": "Undone", "es": "Acción deshecha", "fr": "Action annulée", "de": "Rückgängig gemacht",
                      "it": "Azione annullata", "ja": "元に戻しました"},
    "Ação refeita": {"en": "Redone", "es": "Acción rehecha", "fr": "Action rétablie", "de": "Wiederhergestellt",
                     "it": "Azione ripetuta", "ja": "やり直しました"},

    # ---- diálogos ----
    "Cancelar": {"en": "Cancel", "es": "Cancelar", "fr": "Annuler", "de": "Abbrechen", "it": "Annulla", "ja": "キャンセル"},
    "Nenhum modelo 3D encontrado em:\n{c}": {
        "en": "No 3D models found in:\n{c}", "es": "No se encontraron modelos 3D en:\n{c}",
        "fr": "Aucun modèle 3D trouvé dans :\n{c}", "de": "Keine 3D-Modelle gefunden in:\n{c}",
        "it": "Nessun modello 3D trovato in:\n{c}", "ja": "3Dモデルが見つかりません:\n{c}"},
    "{arq} — selecionar modelos": {
        "en": "{arq} — select models", "es": "{arq} — seleccionar modelos", "fr": "{arq} — sélectionner les modèles",
        "de": "{arq} — Modelle auswählen", "it": "{arq} — seleziona modelli", "ja": "{arq} — モデルを選択"},
    "Modelos neste arquivo: {n}. Selecione os que deseja abrir:": {
        "en": "Models in this file: {n}. Select the ones to open:",
        "es": "Modelos en este archivo: {n}. Selecciona los que quieres abrir:",
        "fr": "Modèles dans ce fichier : {n}. Sélectionnez ceux à ouvrir :",
        "de": "Modelle in dieser Datei: {n}. Wählen Sie die zu öffnenden aus:",
        "it": "Modelli in questo file: {n}. Seleziona quelli da aprire:",
        "ja": "このファイルのモデル数: {n}。開くモデルを選択してください:"},
    "Selecionar todos": {"en": "Select all", "es": "Seleccionar todos", "fr": "Tout sélectionner", "de": "Alle auswählen",
                         "it": "Seleziona tutti", "ja": "すべて選択"},
    "Limpar seleção": {"en": "Clear selection", "es": "Borrar selección", "fr": "Effacer la sélection",
                       "de": "Auswahl aufheben", "it": "Cancella selezione", "ja": "選択を解除"},
    "Não foi possível abrir:": {"en": "Could not open:", "es": "No se pudo abrir:", "fr": "Impossible d'ouvrir :",
                                "de": "Öffnen nicht möglich:", "it": "Impossibile aprire:", "ja": "開けませんでした:"},
    "Objetos na mesa: {n}. O que deseja exportar?": {
        "en": "Objects on bed: {n}. What would you like to export?",
        "es": "Objetos en la cama: {n}. ¿Qué quieres exportar?",
        "fr": "Objets sur le plateau : {n}. Que voulez-vous exporter ?",
        "de": "Objekte auf dem Druckbett: {n}. Was möchten Sie exportieren?",
        "it": "Oggetti sul piatto: {n}. Cosa vuoi esportare?", "ja": "ベッド上のオブジェクト: {n}。何をエクスポートしますか?"},
    "Todos em um arquivo": {"en": "All in one file", "es": "Todos en un archivo", "fr": "Tous dans un fichier",
                            "de": "Alle in einer Datei", "it": "Tutti in un file", "ja": "すべてを1つのファイルに"},
    "Somente o selecionado": {"en": "Selected only", "es": "Solo el seleccionado", "fr": "Uniquement la sélection",
                              "de": "Nur das ausgewählte", "it": "Solo quello selezionato", "ja": "選択したもののみ"},
    "Não foi possível exportar:": {"en": "Could not export:", "es": "No se pudo exportar:", "fr": "Impossible d'exporter :",
                                   "de": "Export nicht möglich:", "it": "Impossibile esportare:", "ja": "エクスポートできませんでした:"},
    "Exportado: {c}": {"en": "Exported: {c}", "es": "Exportado: {c}", "fr": "Exporté : {c}", "de": "Exportiert: {c}",
                       "it": "Esportato: {c}", "ja": "エクスポートしました: {c}"},
    "Captura salva: {c}": {"en": "Screenshot saved: {c}", "es": "Captura guardada: {c}", "fr": "Capture enregistrée : {c}",
                           "de": "Bildschirmfoto gespeichert: {c}", "it": "Screenshot salvato: {c}",
                           "ja": "スクリーンショットを保存しました: {c}"},
    "Não foi possível salvar a captura de tela.": {
        "en": "Could not save the screenshot.", "es": "No se pudo guardar la captura de pantalla.",
        "fr": "Impossible d'enregistrer la capture d'écran.", "de": "Bildschirmfoto konnte nicht gespeichert werden.",
        "it": "Impossibile salvare lo screenshot.", "ja": "スクリーンショットを保存できませんでした。"},
    "Aconteceu um erro inesperado:": {
        "en": "An unexpected error occurred:", "es": "Ocurrió un error inesperado:", "fr": "Une erreur inattendue s'est produite :",
        "de": "Ein unerwarteter Fehler ist aufgetreten:", "it": "Si è verificato un errore imprevisto:",
        "ja": "予期しないエラーが発生しました:"},
    "Detalhes salvos em:": {"en": "Details saved to:", "es": "Detalles guardados en:", "fr": "Détails enregistrés dans :",
                            "de": "Details gespeichert in:", "it": "Dettagli salvati in:", "ja": "詳細の保存先:"},

    # ---- biblioteca ----
    "Pastas": {"en": "Folders", "es": "Carpetas", "fr": "Dossiers", "de": "Ordner", "it": "Cartelle", "ja": "フォルダー"},
    "Adicionar pasta…": {"en": "Add folder…", "es": "Añadir carpeta…", "fr": "Ajouter un dossier…", "de": "Ordner hinzufügen…",
                         "it": "Aggiungi cartella…", "ja": "フォルダーを追加…"},
    "Adicionar pasta à biblioteca": {
        "en": "Add folder to library", "es": "Añadir carpeta a la biblioteca", "fr": "Ajouter un dossier à la bibliothèque",
        "de": "Ordner zur Bibliothek hinzufügen", "it": "Aggiungi cartella alla libreria", "ja": "ライブラリにフォルダーを追加"},
    "Adicionar pasta à biblioteca…": {
        "en": "Add folder to library…", "es": "Añadir carpeta a la biblioteca…", "fr": "Ajouter un dossier à la bibliothèque…",
        "de": "Ordner zur Bibliothek hinzufügen…", "it": "Aggiungi cartella alla libreria…", "ja": "ライブラリにフォルダーを追加…"},
    "Remove a pasta da biblioteca (os arquivos não são apagados)": {
        "en": "Removes the folder from the library (files are not deleted)",
        "es": "Quita la carpeta de la biblioteca (los archivos no se borran)",
        "fr": "Retire le dossier de la bibliothèque (les fichiers ne sont pas supprimés)",
        "de": "Entfernt den Ordner aus der Bibliothek (Dateien werden nicht gelöscht)",
        "it": "Rimuove la cartella dalla libreria (i file non vengono eliminati)",
        "ja": "ライブラリからフォルダーを外します (ファイルは削除されません)"},
    "Incluir subpastas": {"en": "Include subfolders", "es": "Incluir subcarpetas", "fr": "Inclure les sous-dossiers",
                          "de": "Unterordner einbeziehen", "it": "Includi sottocartelle", "ja": "サブフォルダーを含める"},
    "Limpar cache de miniaturas": {
        "en": "Clear thumbnail cache", "es": "Borrar caché de miniaturas", "fr": "Vider le cache des miniatures",
        "de": "Vorschaubild-Cache leeren", "it": "Svuota cache delle miniature", "ja": "サムネイルキャッシュを削除"},
    "Apaga as miniaturas salvas. Elas são geradas de novo quando necessário.": {
        "en": "Deletes saved thumbnails. They are regenerated when needed.",
        "es": "Borra las miniaturas guardadas. Se vuelven a generar cuando hace falta.",
        "fr": "Supprime les miniatures enregistrées. Elles sont régénérées au besoin.",
        "de": "Löscht gespeicherte Vorschaubilder. Sie werden bei Bedarf neu erstellt.",
        "it": "Elimina le miniature salvate. Vengono rigenerate quando serve.",
        "ja": "保存されたサムネイルを削除します。必要に応じて再生成されます。"},
    "Miniaturas em cache: {n} ({mb} MB)": {
        "en": "Cached thumbnails: {n} ({mb} MB)", "es": "Miniaturas en caché: {n} ({mb} MB)",
        "fr": "Miniatures en cache : {n} ({mb} Mo)", "de": "Vorschaubilder im Cache: {n} ({mb} MB)",
        "it": "Miniature in cache: {n} ({mb} MB)", "ja": "キャッシュ済みサムネイル: {n} ({mb} MB)"},
    "Cache vazio": {"en": "Cache is empty", "es": "Caché vacía", "fr": "Cache vide", "de": "Cache ist leer",
                    "it": "Cache vuota", "ja": "キャッシュは空です"},
    "Apagar as miniaturas salvas ({n} · {mb} MB)?\n\nSeus modelos não serão alterados. As miniaturas serão "
    "geradas de novo quando necessário.": {
        "en": "Delete the saved thumbnails ({n} · {mb} MB)?\n\nYour models will not be changed. Thumbnails will be "
              "regenerated when needed.",
        "es": "¿Borrar las miniaturas guardadas ({n} · {mb} MB)?\n\nTus modelos no se modificarán. Las miniaturas se "
              "volverán a generar cuando haga falta.",
        "fr": "Supprimer les miniatures enregistrées ({n} · {mb} Mo) ?\n\nVos modèles ne seront pas modifiés. Les "
              "miniatures seront régénérées au besoin.",
        "de": "Gespeicherte Vorschaubilder löschen ({n} · {mb} MB)?\n\nIhre Modelle werden nicht verändert. Die "
              "Vorschaubilder werden bei Bedarf neu erstellt.",
        "it": "Eliminare le miniature salvate ({n} · {mb} MB)?\n\nI tuoi modelli non verranno modificati. Le "
              "miniature verranno rigenerate quando serve.",
        "ja": "保存されたサムネイル ({n} · {mb} MB) を削除しますか?\n\nモデルは変更されません。サムネイルは"
              "必要に応じて再生成されます。"},
    "Buscar por nome…": {"en": "Search by name…", "es": "Buscar por nombre…", "fr": "Rechercher par nom…",
                         "de": "Nach Namen suchen…", "it": "Cerca per nome…", "ja": "名前で検索…"},
    "Atualizar": {"en": "Refresh", "es": "Actualizar", "fr": "Actualiser", "de": "Aktualisieren", "it": "Aggiorna",
                  "ja": "更新"},
    "Nenhuma pasta na biblioteca.\nUse “Adicionar pasta…” para começar.": {
        "en": "No folders in the library.\nUse “Add folder…” to get started.",
        "es": "No hay carpetas en la biblioteca.\nUsa “Añadir carpeta…” para empezar.",
        "fr": "Aucun dossier dans la bibliothèque.\nUtilisez « Ajouter un dossier… » pour commencer.",
        "de": "Keine Ordner in der Bibliothek.\nMit „Ordner hinzufügen…“ beginnen.",
        "it": "Nessuna cartella nella libreria.\nUsa “Aggiungi cartella…” per iniziare.",
        "ja": "ライブラリにフォルダーがありません。\n「フォルダーを追加…」から始めましょう。"},
    "Nenhuma pasta na biblioteca.\nClique em “+” para adicionar.": {
        "en": "No folders in the library.\nClick “+” to add one.",
        "es": "No hay carpetas en la biblioteca.\nHaz clic en “+” para añadir.",
        "fr": "Aucun dossier dans la bibliothèque.\nCliquez sur « + » pour en ajouter.",
        "de": "Keine Ordner in der Bibliothek.\nZum Hinzufügen auf „+“ klicken.",
        "it": "Nessuna cartella nella libreria.\nFai clic su “+” per aggiungerne una.",
        "ja": "ライブラリにフォルダーがありません。\n「+」をクリックして追加します。"},
    "Duplo clique: abrir   ·   Botão direito: mais opções": {
        "en": "Double-click: open   ·   Right-click: more options",
        "es": "Doble clic: abrir   ·   Botón derecho: más opciones",
        "fr": "Double-clic : ouvrir   ·   Clic droit : plus d'options",
        "de": "Doppelklick: öffnen   ·   Rechtsklick: weitere Optionen",
        "it": "Doppio clic: apri   ·   Tasto destro: altre opzioni",
        "ja": "ダブルクリック: 開く   ·   右クリック: その他のオプション"},
    "Detalhes": {"en": "Details", "es": "Detalles", "fr": "Détails", "de": "Details", "it": "Dettagli", "ja": "詳細"},
    "Todas as pastas": {"en": "All folders", "es": "Todas las carpetas", "fr": "Tous les dossiers", "de": "Alle Ordner",
                        "it": "Tutte le cartelle", "ja": "すべてのフォルダー"},
    "Modelos: {n}": {"en": "Models: {n}", "es": "Modelos: {n}", "fr": "Modèles : {n}", "de": "Modelle: {n}",
                     "it": "Modelli: {n}", "ja": "モデル: {n}"},
    "(limite de {n})": {"en": "(limit {n})", "es": "(límite de {n})", "fr": "(limite de {n})", "de": "(Limit {n})",
                        "it": "(limite di {n})", "ja": "(上限 {n})"},
    "Selecione um modelo\npara ver os detalhes": {
        "en": "Select a model\nto see its details", "es": "Selecciona un modelo\npara ver los detalles",
        "fr": "Sélectionnez un modèle\npour voir les détails", "de": "Modell auswählen,\num Details zu sehen",
        "it": "Seleziona un modello\nper vedere i dettagli", "ja": "モデルを選択すると\n詳細が表示されます"},
    "Gerando miniatura…": {"en": "Generating thumbnail…", "es": "Generando miniatura…", "fr": "Création de la miniature…",
                           "de": "Vorschaubild wird erstellt…", "it": "Generazione miniatura…", "ja": "サムネイルを生成中…"},
    "Triângulos": {"en": "Triangles", "es": "Triángulos", "fr": "Triangles", "de": "Dreiecke", "it": "Triangoli",
                   "ja": "三角形"},
    "Modelos 3D no arquivo": {"en": "3D models in file", "es": "Modelos 3D en el archivo", "fr": "Modèles 3D dans le fichier",
                              "de": "3D-Modelle in der Datei", "it": "Modelli 3D nel file", "ja": "ファイル内の3Dモデル"},
    "arquivo .zip ilegível": {"en": "unreadable .zip file", "es": "archivo .zip ilegible", "fr": "fichier .zip illisible",
                              "de": "unlesbare .zip-Datei", "it": "file .zip illeggibile", "ja": "読み取れない.zipファイル"},
    "Tamanho": {"en": "Size", "es": "Tamaño", "fr": "Taille", "de": "Größe", "it": "Dimensione", "ja": "サイズ"},
    "Modificado em": {"en": "Modified", "es": "Modificado", "fr": "Modifié le", "de": "Geändert am", "it": "Modificato il",
                      "ja": "更新日時"},
    "Abrir {n} modelos juntos": {
        "en": "Open {n} models together", "es": "Abrir {n} modelos juntos", "fr": "Ouvrir {n} modèles ensemble",
        "de": "{n} Modelle zusammen öffnen", "it": "Apri {n} modelli insieme", "ja": "{n} 個のモデルをまとめて開く"},
    "Adicionar à mesa": {"en": "Add to bed", "es": "Añadir a la cama", "fr": "Ajouter au plateau",
                         "de": "Zum Druckbett hinzufügen", "it": "Aggiungi al piatto", "ja": "ベッドに追加"},
    "Mostrar na pasta": {"en": "Show in folder", "es": "Mostrar en la carpeta", "fr": "Afficher dans le dossier",
                         "de": "Im Ordner anzeigen", "it": "Mostra nella cartella", "ja": "フォルダーで表示"},

    # ---- mensagens de leitura de arquivos ----
    "O arquivo está vazio ou corrompido.": {
        "en": "The file is empty or corrupted.", "es": "El archivo está vacío o dañado.", "fr": "Le fichier est vide ou corrompu.",
        "de": "Die Datei ist leer oder beschädigt.", "it": "Il file è vuoto o danneggiato.", "ja": "ファイルが空か破損しています。"},
    "Não foi possível ler este arquivo como STL.": {
        "en": "Could not read this file as STL.", "es": "No se pudo leer este archivo como STL.",
        "fr": "Impossible de lire ce fichier en tant que STL.", "de": "Diese Datei konnte nicht als STL gelesen werden.",
        "it": "Impossibile leggere questo file come STL.", "ja": "このファイルをSTLとして読み込めませんでした。"},
    "Nenhum triângulo encontrado neste arquivo.": {
        "en": "No triangles found in this file.", "es": "No se encontraron triángulos en este archivo.",
        "fr": "Aucun triangle trouvé dans ce fichier.", "de": "Keine Dreiecke in dieser Datei gefunden.",
        "it": "Nessun triangolo trovato in questo file.", "ja": "このファイルに三角形が見つかりません。"},
    "O arquivo não tem triângulos válidos.": {
        "en": "The file has no valid triangles.", "es": "El archivo no tiene triángulos válidos.",
        "fr": "Le fichier ne contient aucun triangle valide.", "de": "Die Datei enthält keine gültigen Dreiecke.",
        "it": "Il file non contiene triangoli validi.", "ja": "ファイルに有効な三角形がありません。"},
    "Este 3MF está corrompido (não é um arquivo compactado válido).": {
        "en": "This 3MF is corrupted (not a valid compressed file).",
        "es": "Este 3MF está dañado (no es un archivo comprimido válido).",
        "fr": "Ce 3MF est corrompu (ce n'est pas une archive valide).",
        "de": "Diese 3MF-Datei ist beschädigt (kein gültiges Archiv).",
        "it": "Questo 3MF è danneggiato (non è un archivio valido).", "ja": "この3MFは破損しています (有効な圧縮ファイルではありません)。"},
    "O 3MF aponta para uma parte que não existe: {p}": {
        "en": "The 3MF refers to a part that does not exist: {p}", "es": "El 3MF hace referencia a una parte inexistente: {p}",
        "fr": "Le 3MF fait référence à une partie inexistante : {p}", "de": "Die 3MF verweist auf einen nicht vorhandenen Teil: {p}",
        "it": "Il 3MF fa riferimento a una parte inesistente: {p}", "ja": "3MFが存在しないパーツを参照しています: {p}"},
    "Nenhuma peça encontrada dentro deste 3MF.": {
        "en": "No parts found inside this 3MF.", "es": "No se encontraron piezas dentro de este 3MF.",
        "fr": "Aucune pièce trouvée dans ce 3MF.", "de": "Keine Teile in dieser 3MF-Datei gefunden.",
        "it": "Nessun pezzo trovato in questo 3MF.", "ja": "この3MFにパーツが見つかりません。"},
    "Não foi possível ler este arquivo como PLY.": {
        "en": "Could not read this file as PLY.", "es": "No se pudo leer este archivo como PLY.",
        "fr": "Impossible de lire ce fichier en tant que PLY.", "de": "Diese Datei konnte nicht als PLY gelesen werden.",
        "it": "Impossibile leggere questo file come PLY.", "ja": "このファイルをPLYとして読み込めませんでした。"},
    "Este PLY não tem faces (parece ser só uma nuvem de pontos).": {
        "en": "This PLY has no faces (it looks like a point cloud).",
        "es": "Este PLY no tiene caras (parece una nube de puntos).",
        "fr": "Ce PLY n'a pas de faces (il semble s'agir d'un nuage de points).",
        "de": "Diese PLY-Datei hat keine Flächen (offenbar eine Punktwolke).",
        "it": "Questo PLY non ha facce (sembra una nuvola di punti).", "ja": "このPLYには面がありません (点群のようです)。"},
    "Formato de PLY desconhecido.": {
        "en": "Unknown PLY format.", "es": "Formato PLY desconocido.", "fr": "Format PLY inconnu.",
        "de": "Unbekanntes PLY-Format.", "it": "Formato PLY sconosciuto.", "ja": "不明なPLY形式です。"},

    # ---- biblioteca por pastas (v1.4) ----
    "Voltar": {"en": "Back", "es": "Volver", "fr": "Retour", "de": "Zurück", "it": "Indietro", "ja": "戻る"},
    "Voltar para a pasta anterior": {
        "en": "Go back to the previous folder", "es": "Volver a la carpeta anterior", "fr": "Revenir au dossier précédent",
        "de": "Zurück zum vorherigen Ordner", "it": "Torna alla cartella precedente", "ja": "前のフォルダーに戻る"},
    "Resultados da busca": {"en": "Search results", "es": "Resultados de la búsqueda", "fr": "Résultats de la recherche",
                            "de": "Suchergebnisse", "it": "Risultati della ricerca", "ja": "検索結果"},
    "Entrar na pasta": {"en": "Open folder", "es": "Entrar en la carpeta", "fr": "Ouvrir le dossier",
                        "de": "Ordner öffnen", "it": "Apri cartella", "ja": "フォルダーを開く"},
    "Abrir todos juntos": {"en": "Open all together", "es": "Abrir todos juntos", "fr": "Tout ouvrir ensemble",
                           "de": "Alle zusammen öffnen", "it": "Apri tutti insieme", "ja": "すべてまとめて開く"},
    "Adicionar todos à mesa": {"en": "Add all to bed", "es": "Añadir todos a la cama", "fr": "Tout ajouter au plateau",
                               "de": "Alle zum Druckbett hinzufügen", "it": "Aggiungi tutti al piatto",
                               "ja": "すべてベッドに追加"},
    "Mostrar no Explorer": {"en": "Show in Explorer", "es": "Mostrar en el Explorador", "fr": "Afficher dans l'Explorateur",
                            "de": "Im Explorer anzeigen", "it": "Mostra in Esplora risorse", "ja": "エクスプローラーで表示"},
    "Subpastas": {"en": "Subfolders", "es": "Subcarpetas", "fr": "Sous-dossiers", "de": "Unterordner", "it": "Sottocartelle",
                  "ja": "サブフォルダー"},
    "Tamanho total": {"en": "Total size", "es": "Tamaño total", "fr": "Taille totale", "de": "Gesamtgröße",
                      "it": "Dimensione totale", "ja": "合計サイズ"},
    "Abrir {n} modelos de uma vez? Isso pode demorar um pouco.": {
        "en": "Open {n} models at once? This may take a while.",
        "es": "¿Abrir {n} modelos a la vez? Puede tardar un poco.",
        "fr": "Ouvrir {n} modèles à la fois ? Cela peut prendre un moment.",
        "de": "{n} Modelle auf einmal öffnen? Das kann etwas dauern.",
        "it": "Aprire {n} modelli contemporaneamente? Potrebbe volerci un po'.",
        "ja": "{n} 個のモデルを一度に開きますか? 少し時間がかかる場合があります。"},
    "Miniaturas": {"en": "Thumbnails", "es": "Miniaturas", "fr": "Miniatures", "de": "Miniaturen", "it": "Miniature",
                   "ja": "サムネイル"},
    "Lista": {"en": "List", "es": "Lista", "fr": "Liste", "de": "Liste", "it": "Elenco", "ja": "一覧"},
    "Mostrar como miniaturas": {"en": "Show as thumbnails", "es": "Mostrar como miniaturas", "fr": "Afficher en miniatures",
                                "de": "Als Miniaturen anzeigen", "it": "Mostra come miniature", "ja": "サムネイルで表示"},
    "Mostrar como lista": {"en": "Show as list", "es": "Mostrar como lista", "fr": "Afficher en liste",
                           "de": "Als Liste anzeigen", "it": "Mostra come elenco", "ja": "一覧で表示"},
    "Tamanho das miniaturas (Ctrl + roda do mouse)": {
        "en": "Thumbnail size (Ctrl + mouse wheel)", "es": "Tamaño de las miniaturas (Ctrl + rueda del ratón)",
        "fr": "Taille des miniatures (Ctrl + molette)", "de": "Miniaturgröße (Strg + Mausrad)",
        "it": "Dimensione miniature (Ctrl + rotella del mouse)", "ja": "サムネイルのサイズ (Ctrl + マウスホイール)"},
    # ---- fatiador (1.7)
    "Fatiador (impressão 3D)": {"en": "Slicer (3D printing)", "es": "Laminador (impresión 3D)",
        "fr": "Trancheur (impression 3D)", "de": "Slicer (3D-Druck)", "it": "Slicer (stampa 3D)",
        "ja": "スライサー (3Dプリント)"},
    "Abrir no fatiador ({f})": {"en": "Open in slicer ({f})", "es": "Abrir en el laminador ({f})",
        "fr": "Ouvrir dans le trancheur ({f})", "de": "Im Slicer öffnen ({f})", "it": "Apri nello slicer ({f})",
        "ja": "スライサーで開く ({f})"},
    "Abrindo no {f}…": {"en": "Opening in {f}…", "es": "Abriendo en {f}…", "fr": "Ouverture dans {f}…",
        "de": "Wird in {f} geöffnet…", "it": "Apertura in {f}…", "ja": "{f} で開いています…"},
    "(não encontrado)": {"en": "(not found)", "es": "(no encontrado)", "fr": "(introuvable)",
        "de": "(nicht gefunden)", "it": "(non trovato)", "ja": "(見つかりません)"},
    "Procurar…": {"en": "Browse…", "es": "Buscar…", "fr": "Parcourir…", "de": "Durchsuchen…", "it": "Sfoglia…",
        "ja": "参照…"},
    "Onde está o fatiador?": {"en": "Where is the slicer?", "es": "¿Dónde está el laminador?",
        "fr": "Où est le trancheur ?", "de": "Wo ist der Slicer?", "it": "Dov'è lo slicer?", "ja": "スライサーはどこですか？"},
    "Programas": {"en": "Programs", "es": "Programas", "fr": "Programmes", "de": "Programme", "it": "Programmi",
        "ja": "プログラム"},
    "{f} não foi encontrado neste computador. Indique onde está o programa.": {
        "en": "{f} was not found on this computer. Show where the program is.",
        "es": "{f} no se encontró en este equipo. Indica dónde está el programa.",
        "fr": "{f} est introuvable sur cet ordinateur. Indiquez où se trouve le programme.",
        "de": "{f} wurde auf diesem Computer nicht gefunden. Zeigen Sie, wo das Programm ist.",
        "it": "{f} non è stato trovato su questo computer. Indica dove si trova il programma.",
        "ja": "{f} がこのコンピューターに見つかりません。プログラムの場所を指定してください。"},
    "Não foi possível abrir no {f}: {e}": {"en": "Could not open in {f}: {e}", "es": "No se pudo abrir en {f}: {e}",
        "fr": "Impossible d'ouvrir dans {f} : {e}", "de": "Konnte nicht in {f} geöffnet werden: {e}",
        "it": "Impossibile aprire in {f}: {e}", "ja": "{f} で開けませんでした: {e}"},
    "Não foi possível preparar o arquivo: {e}": {"en": "Could not prepare the file: {e}",
        "es": "No se pudo preparar el archivo: {e}", "fr": "Impossible de préparer le fichier : {e}",
        "de": "Die Datei konnte nicht vorbereitet werden: {e}", "it": "Impossibile preparare il file: {e}",
        "ja": "ファイルを準備できませんでした: {e}"},
    "Para quem imprime em 3D: o botão direito no modelo (na biblioteca ou na mesa) ganha 'Abrir no fatiador', que abre o modelo direto no programa escolhido aqui.": {
        "en": "For 3D printing: right-clicking a model (in the library or on the plate) adds 'Open in slicer', which opens the model straight in the program chosen here.",
        "es": "Para quien imprime en 3D: el clic derecho en el modelo (en la biblioteca o en la cama) muestra 'Abrir en el laminador', que abre el modelo directamente en el programa elegido aquí.",
        "fr": "Pour l'impression 3D : le clic droit sur un modèle (dans la bibliothèque ou sur le plateau) propose « Ouvrir dans le trancheur », qui ouvre le modèle directement dans le programme choisi ici.",
        "de": "Für den 3D-Druck: Ein Rechtsklick auf ein Modell (in der Bibliothek oder auf dem Druckbett) bietet „Im Slicer öffnen“, das das Modell direkt im hier gewählten Programm öffnet.",
        "it": "Per la stampa 3D: il clic destro su un modello (nella libreria o sul piano) mostra 'Apri nello slicer', che apre il modello direttamente nel programma scelto qui.",
        "ja": "3Dプリント用: モデルを右クリック（ライブラリまたはプレート上）すると「スライサーで開く」が表示され、ここで選んだプログラムでモデルを直接開きます。"},

    # ---- biblioteca estilo Explorer (v1.7) ----
    "Digite um nome.": {"en": "Type a name.", "es": "Escribe un nombre.", "fr": "Saisissez un nom.",
                        "de": "Gib einen Namen ein.", "it": "Digita un nome.", "ja": "名前を入力してください。"},
    "O nome não pode ter estes caracteres: {c}": {
        "en": "The name can't contain these characters: {c}", "es": "El nombre no puede tener estos caracteres: {c}",
        "fr": "Le nom ne peut pas contenir ces caractères : {c}", "de": "Der Name darf diese Zeichen nicht enthalten: {c}",
        "it": "Il nome non può contenere questi caratteri: {c}", "ja": "名前に次の文字は使えません: {c}"},
    "O nome não pode terminar com ponto.": {
        "en": "The name can't end with a period.", "es": "El nombre no puede terminar en punto.",
        "fr": "Le nom ne peut pas se terminer par un point.", "de": "Der Name darf nicht mit einem Punkt enden.",
        "it": "Il nome non può terminare con un punto.", "ja": "名前の最後にピリオドは使えません。"},
    "Esse nome é reservado pelo Windows.": {
        "en": "That name is reserved by Windows.", "es": "Ese nombre está reservado por Windows.",
        "fr": "Ce nom est réservé par Windows.", "de": "Dieser Name ist von Windows reserviert.",
        "it": "Questo nome è riservato da Windows.", "ja": "その名前は Windows で予約されています。"},
    "Pasta · modificada em {d}": {
        "en": "Folder · modified {d}", "es": "Carpeta · modificada el {d}", "fr": "Dossier · modifié le {d}",
        "de": "Ordner · geändert am {d}", "it": "Cartella · modificata il {d}", "ja": "フォルダー · 更新日時 {d}"},
    "Arquivo com o mesmo nome": {
        "en": "File with the same name", "es": "Archivo con el mismo nombre", "fr": "Fichier portant le même nom",
        "de": "Datei mit gleichem Namen", "it": "File con lo stesso nome", "ja": "同じ名前のファイル"},
    "Já existe “{n}” na pasta “{p}”.": {
        "en": "“{n}” already exists in the folder “{p}”.", "es": "Ya existe “{n}” en la carpeta “{p}”.",
        "fr": "« {n} » existe déjà dans le dossier « {p} ».", "de": "„{n}“ ist im Ordner „{p}“ bereits vorhanden.",
        "it": "“{n}” esiste già nella cartella “{p}”.", "ja": "フォルダー「{p}」には既に「{n}」があります。"},
    "Fazer o mesmo nos próximos {n} itens repetidos": {
        "en": "Do the same for the next {n} duplicates", "es": "Hacer lo mismo con los próximos {n} repetidos",
        "fr": "Faire de même pour les {n} doublons suivants", "de": "Bei den nächsten {n} Duplikaten genauso verfahren",
        "it": "Fai lo stesso per i prossimi {n} duplicati", "ja": "残りの {n} 件の重複にも同じ操作を行う"},
    "Cancelar tudo": {"en": "Cancel all", "es": "Cancelar todo", "fr": "Tout annuler", "de": "Alles abbrechen",
                      "it": "Annulla tutto", "ja": "すべてキャンセル"},
    "Mover ou copiar para…": {"en": "Move or copy to…", "es": "Mover o copiar a…", "fr": "Déplacer ou copier vers…",
                              "de": "Verschieben oder kopieren nach…", "it": "Sposta o copia in…",
                              "ja": "移動またはコピー…"},
    "Outra pasta…": {"en": "Other folder…", "es": "Otra carpeta…", "fr": "Autre dossier…", "de": "Anderer Ordner…",
                     "it": "Altra cartella…", "ja": "別のフォルダー…"},
    "Copiar para cá": {"en": "Copy here", "es": "Copiar aquí", "fr": "Copier ici", "de": "Hierher kopieren",
                       "it": "Copia qui", "ja": "ここにコピー"},
    "Mover para cá": {"en": "Move here", "es": "Mover aquí", "fr": "Déplacer ici", "de": "Hierher verschieben",
                      "it": "Sposta qui", "ja": "ここに移動"},
    "Escolher pasta de destino": {
        "en": "Choose destination folder", "es": "Elegir carpeta de destino", "fr": "Choisir le dossier de destination",
        "de": "Zielordner wählen", "it": "Scegli cartella di destinazione", "ja": "移動先フォルダーを選択"},
    "O que fazer com os itens em “{p}”?": {
        "en": "What should be done with the items in “{p}”?", "es": "¿Qué hacer con los elementos en “{p}”?",
        "fr": "Que faire des éléments dans « {p} » ?", "de": "Was soll mit den Elementen in „{p}“ geschehen?",
        "it": "Cosa fare con gli elementi in “{p}”?", "ja": "「{p}」に対してどうしますか?"},
    "Mover para “{p}”": {"en": "Move to “{p}”", "es": "Mover a “{p}”", "fr": "Déplacer vers « {p} »",
                         "de": "Nach „{p}“ verschieben", "it": "Sposta in “{p}”", "ja": "「{p}」に移動"},
    "Copiar para “{p}”": {"en": "Copy to “{p}”", "es": "Copiar a “{p}”", "fr": "Copier vers « {p} »",
                          "de": "Nach „{p}“ kopieren", "it": "Copia in “{p}”", "ja": "「{p}」にコピー"},
    "Nova aba (Ctrl+T)": {"en": "New tab (Ctrl+T)", "es": "Nueva pestaña (Ctrl+T)", "fr": "Nouvel onglet (Ctrl+T)",
                          "de": "Neuer Tab (Strg+T)", "it": "Nuova scheda (Ctrl+T)", "ja": "新しいタブ (Ctrl+T)"},
    "Clique: abre na janela ativa\nCtrl + clique: abre na próxima": {
        "en": "Click: opens in the active pane\nCtrl + click: opens in the next one",
        "es": "Clic: abre en el panel activo\nCtrl + clic: abre en el siguiente",
        "fr": "Clic : ouvre dans le volet actif\nCtrl + clic : ouvre dans le suivant",
        "de": "Klick: öffnet im aktiven Bereich\nStrg + Klick: öffnet im nächsten",
        "it": "Clic: apre nel riquadro attivo\nCtrl + clic: apre nel successivo",
        "ja": "クリック: アクティブなウィンドウで開く\nCtrl + クリック: 次のウィンドウで開く"},
    "Uma janela": {"en": "One pane", "es": "Un panel", "fr": "Un volet", "de": "Ein Bereich", "it": "Un riquadro",
                   "ja": "1 ウィンドウ"},
    "Duas janelas lado a lado": {"en": "Two panes side by side", "es": "Dos paneles lado a lado",
                                 "fr": "Deux volets côte à côte", "de": "Zwei Bereiche nebeneinander",
                                 "it": "Due riquadri affiancati", "ja": "2 ウィンドウ (横並び)"},
    "Três janelas (uma grande e duas menores)": {
        "en": "Three panes (one large, two small)", "es": "Tres paneles (uno grande y dos pequeños)",
        "fr": "Trois volets (un grand et deux petits)", "de": "Drei Bereiche (ein großer, zwei kleine)",
        "it": "Tre riquadri (uno grande e due piccoli)", "ja": "3 ウィンドウ (大 1・小 2)"},
    "Quatro janelas em grade": {"en": "Four panes in a grid", "es": "Cuatro paneles en cuadrícula",
                                "fr": "Quatre volets en grille", "de": "Vier Bereiche im Raster",
                                "it": "Quattro riquadri a griglia", "ja": "4 ウィンドウ (グリッド)"},
    "Duplo clique: abrir   ·   Botão direito: mais opções   ·   Arraste pra mover (Ctrl copia)   ·   F6: próxima janela": {
        "en": "Double-click: open   ·   Right-click: more options   ·   Drag to move (Ctrl copies)   ·   F6: next pane",
        "es": "Doble clic: abrir   ·   Clic derecho: más opciones   ·   Arrastra para mover (Ctrl copia)   ·   F6: siguiente panel",
        "fr": "Double-clic : ouvrir   ·   Clic droit : plus d'options   ·   Glisser pour déplacer (Ctrl copie)   ·   F6 : volet suivant",
        "de": "Doppelklick: öffnen   ·   Rechtsklick: weitere Optionen   ·   Ziehen zum Verschieben (Strg kopiert)   ·   F6: nächster Bereich",
        "it": "Doppio clic: apri   ·   Clic destro: altre opzioni   ·   Trascina per spostare (Ctrl copia)   ·   F6: riquadro successivo",
        "ja": "ダブルクリック: 開く   ·   右クリック: その他   ·   ドラッグで移動 (Ctrl でコピー)   ·   F6: 次のウィンドウ"},
    "Recortar": {"en": "Cut", "es": "Cortar", "fr": "Couper", "de": "Ausschneiden", "it": "Taglia", "ja": "切り取り"},
    "Copiar": {"en": "Copy", "es": "Copiar", "fr": "Copier", "de": "Kopieren", "it": "Copia", "ja": "コピー"},
    "Duplicar": {"en": "Duplicate", "es": "Duplicar", "fr": "Dupliquer", "de": "Duplizieren", "it": "Duplica",
                 "ja": "複製"},
    "Renomear": {"en": "Rename", "es": "Cambiar nombre", "fr": "Renommer", "de": "Umbenennen", "it": "Rinomina",
                 "ja": "名前の変更"},
    "Excluir": {"en": "Delete", "es": "Eliminar", "fr": "Supprimer", "de": "Löschen", "it": "Elimina", "ja": "削除"},
    "Nova pasta": {"en": "New folder", "es": "Nueva carpeta", "fr": "Nouveau dossier", "de": "Neuer Ordner",
                   "it": "Nuova cartella", "ja": "新しいフォルダー"},
    "Colar": {"en": "Paste", "es": "Pegar", "fr": "Coller", "de": "Einfügen", "it": "Incolla", "ja": "貼り付け"},
    "Pasta criada: “{n}”": {"en": "Folder created: “{n}”", "es": "Carpeta creada: “{n}”",
                            "fr": "Dossier créé : « {n} »", "de": "Ordner erstellt: „{n}“",
                            "it": "Cartella creata: “{n}”", "ja": "フォルダーを作成しました:「{n}」"},
    "Renomeado para “{n}”": {"en": "Renamed to “{n}”", "es": "Renombrado a “{n}”", "fr": "Renommé en « {n} »",
                             "de": "Umbenannt in „{n}“", "it": "Rinominato in “{n}”", "ja": "「{n}」に名前を変更しました"},
    "Mandar “{n}” para a Lixeira?": {
        "en": "Move “{n}” to the Recycle Bin?", "es": "¿Enviar “{n}” a la Papelera?",
        "fr": "Envoyer « {n} » à la Corbeille ?", "de": "„{n}“ in den Papierkorb verschieben?",
        "it": "Spostare “{n}” nel Cestino?", "ja": "「{n}」をごみ箱に移動しますか?"},
    "Mandar {n} itens para a Lixeira?": {
        "en": "Move {n} items to the Recycle Bin?", "es": "¿Enviar {n} elementos a la Papelera?",
        "fr": "Envoyer {n} éléments à la Corbeille ?", "de": "{n} Elemente in den Papierkorb verschieben?",
        "it": "Spostare {n} elementi nel Cestino?", "ja": "{n} 個の項目をごみ箱に移動しますか?"},
    "Dá pra recuperar pela Lixeira do Windows ou com Desfazer (Ctrl+Z).": {
        "en": "You can get them back from the Windows Recycle Bin or with Undo (Ctrl+Z).",
        "es": "Se pueden recuperar desde la Papelera de Windows o con Deshacer (Ctrl+Z).",
        "fr": "Vous pouvez les récupérer depuis la Corbeille de Windows ou avec Annuler (Ctrl+Z).",
        "de": "Du kannst sie aus dem Windows-Papierkorb oder mit Rückgängig (Strg+Z) wiederherstellen.",
        "it": "Puoi recuperarli dal Cestino di Windows o con Annulla (Ctrl+Z).",
        "ja": "Windows のごみ箱か、元に戻す (Ctrl+Z) で復元できます。"},
    "Mandar para a Lixeira": {"en": "Move to Recycle Bin", "es": "Enviar a la Papelera", "fr": "Envoyer à la Corbeille",
                              "de": "In den Papierkorb", "it": "Sposta nel Cestino", "ja": "ごみ箱に移動"},
    "Extraído em “{n}”": {"en": "Extracted to “{n}”", "es": "Extraído en “{n}”", "fr": "Extrait dans « {n} »",
                          "de": "Entpackt nach „{n}“", "it": "Estratto in “{n}”", "ja": "「{n}」に展開しました"},
    "Desfeito: {d}": {"en": "Undone: {d}", "es": "Deshecho: {d}", "fr": "Annulé : {d}", "de": "Rückgängig: {d}",
                      "it": "Annullato: {d}", "ja": "元に戻しました: {d}"},
    "cópia": {"en": "copy", "es": "copia", "fr": "copie", "de": "Kopie", "it": "copia", "ja": "コピー"},
    "“{n}” não está mais lá.": {"en": "“{n}” is no longer there.", "es": "“{n}” ya no está allí.",
                                "fr": "« {n} » n'est plus là.", "de": "„{n}“ ist nicht mehr da.",
                                "it": "“{n}” non c'è più.", "ja": "「{n}」が見つかりません。"},
    "Já existe outro “{n}” no lugar original.": {
        "en": "There is already another “{n}” in the original place.",
        "es": "Ya hay otro “{n}” en el lugar original.", "fr": "Il y a déjà un autre « {n} » à l'emplacement d'origine.",
        "de": "Am ursprünglichen Ort gibt es bereits ein anderes „{n}“.",
        "it": "Esiste già un altro “{n}” nella posizione originale.", "ja": "元の場所に別の「{n}」が既にあります。"},
    "Substituir": {"en": "Replace", "es": "Reemplazar", "fr": "Remplacer", "de": "Ersetzen", "it": "Sostituisci",
                   "ja": "置き換える"},
    "O que já está lá vai pra Lixeira": {
        "en": "The existing one goes to the Recycle Bin", "es": "El que ya está va a la Papelera",
        "fr": "L'existant part à la Corbeille", "de": "Das vorhandene kommt in den Papierkorb",
        "it": "Quello esistente va nel Cestino", "ja": "既存のものはごみ箱へ"},
    "Manter os dois": {"en": "Keep both", "es": "Conservar ambos", "fr": "Garder les deux", "de": "Beide behalten",
                       "it": "Mantieni entrambi", "ja": "両方とも残す"},
    "O novo fica como “{n}”": {"en": "The new one becomes “{n}”", "es": "El nuevo queda como “{n}”",
                               "fr": "Le nouveau devient « {n} »", "de": "Das neue heißt „{n}“",
                               "it": "Il nuovo diventa “{n}”", "ja": "新しいものは「{n}」になります"},
    "Pular": {"en": "Skip", "es": "Omitir", "fr": "Ignorer", "de": "Überspringen", "it": "Salta", "ja": "スキップ"},
    "Não mexe nesse item": {"en": "Leave this item alone", "es": "No toca este elemento", "fr": "Ne touche pas à cet élément",
                            "de": "Dieses Element nicht anfassen", "it": "Non tocca questo elemento",
                            "ja": "この項目はそのまま"},
    "Para onde vão os {n} itens?": {"en": "Where should the {n} items go?", "es": "¿A dónde van los {n} elementos?",
                                    "fr": "Où vont les {n} éléments ?", "de": "Wohin sollen die {n} Elemente?",
                                    "it": "Dove vanno i {n} elementi?", "ja": "{n} 個の項目の移動先は?"},
    "Para onde vai o item?": {"en": "Where should the item go?", "es": "¿A dónde va el elemento?",
                              "fr": "Où va l'élément ?", "de": "Wohin soll das Element?", "it": "Dove va l'elemento?",
                              "ja": "項目の移動先は?"},
    "Abrir em nova aba": {"en": "Open in new tab", "es": "Abrir en una pestaña nueva", "fr": "Ouvrir dans un nouvel onglet",
                          "de": "In neuem Tab öffnen", "it": "Apri in una nuova scheda", "ja": "新しいタブで開く"},
    "Extrair aqui": {"en": "Extract here", "es": "Extraer aquí", "fr": "Extraire ici", "de": "Hier entpacken",
                     "it": "Estrai qui", "ja": "ここに展開"},
    "Colar dentro desta pasta": {"en": "Paste into this folder", "es": "Pegar dentro de esta carpeta",
                                 "fr": "Coller dans ce dossier", "de": "In diesen Ordner einfügen",
                                 "it": "Incolla in questa cartella", "ja": "このフォルダーに貼り付け"},
    "“{a}” movido para “{p}”": {"en": "“{a}” moved to “{p}”", "es": "“{a}” movido a “{p}”",
                                "fr": "« {a} » déplacé vers « {p} »", "de": "„{a}“ nach „{p}“ verschoben",
                                "it": "“{a}” spostato in “{p}”", "ja": "「{a}」を「{p}」に移動しました"},
    "“{a}” copiado para “{p}”": {"en": "“{a}” copied to “{p}”", "es": "“{a}” copiado a “{p}”",
                                 "fr": "« {a} » copié vers « {p} »", "de": "„{a}“ nach „{p}“ kopiert",
                                 "it": "“{a}” copiato in “{p}”", "ja": "「{a}」を「{p}」にコピーしました"},
    "Cópia criada: “{a}”": {"en": "Copy created: “{a}”", "es": "Copia creada: “{a}”", "fr": "Copie créée : « {a} »",
                            "de": "Kopie erstellt: „{a}“", "it": "Copia creata: “{a}”", "ja": "コピーを作成しました:「{a}」"},
    "“{a}” foi para a Lixeira": {"en": "“{a}” moved to the Recycle Bin", "es": "“{a}” se envió a la Papelera",
                                 "fr": "« {a} » envoyé à la Corbeille", "de": "„{a}“ in den Papierkorb verschoben",
                                 "it": "“{a}” spostato nel Cestino", "ja": "「{a}」をごみ箱に移動しました"},
    "{n} itens movidos para “{p}”": {"en": "{n} items moved to “{p}”", "es": "{n} elementos movidos a “{p}”",
                                     "fr": "{n} éléments déplacés vers « {p} »", "de": "{n} Elemente nach „{p}“ verschoben",
                                     "it": "{n} elementi spostati in “{p}”", "ja": "{n} 個の項目を「{p}」に移動しました"},
    "{n} itens copiados para “{p}”": {"en": "{n} items copied to “{p}”", "es": "{n} elementos copiados a “{p}”",
                                      "fr": "{n} éléments copiés vers « {p} »", "de": "{n} Elemente nach „{p}“ kopiert",
                                      "it": "{n} elementi copiati in “{p}”", "ja": "{n} 個の項目を「{p}」にコピーしました"},
    "{n} cópias criadas": {"en": "{n} copies created", "es": "{n} copias creadas", "fr": "{n} copies créées",
                           "de": "{n} Kopien erstellt", "it": "{n} copie create", "ja": "{n} 個のコピーを作成しました"},
    "{n} itens foram para a Lixeira": {"en": "{n} items moved to the Recycle Bin", "es": "{n} elementos se enviaron a la Papelera",
                                       "fr": "{n} éléments envoyés à la Corbeille", "de": "{n} Elemente in den Papierkorb verschoben",
                                       "it": "{n} elementi spostati nel Cestino", "ja": "{n} 個の項目をごみ箱に移動しました"},
    "Abra uma pasta pra colar dentro dela.": {
        "en": "Open a folder to paste into it.", "es": "Abre una carpeta para pegar dentro.",
        "fr": "Ouvrez un dossier pour y coller.", "de": "Öffne einen Ordner, um darin einzufügen.",
        "it": "Apri una cartella per incollarci dentro.", "ja": "貼り付けるにはフォルダーを開いてください。"},
    "Movendo…": {"en": "Moving…", "es": "Moviendo…", "fr": "Déplacement…", "de": "Verschieben…", "it": "Spostamento…",
                 "ja": "移動中…"},
    "Copiando…": {"en": "Copying…", "es": "Copiando…", "fr": "Copie…", "de": "Kopieren…", "it": "Copia in corso…",
                  "ja": "コピー中…"},
    "Extraindo…": {"en": "Extracting…", "es": "Extrayendo…", "fr": "Extraction…", "de": "Entpacken…",
                   "it": "Estrazione…", "ja": "展開中…"},
    "Abra uma pasta pra criar outra dentro dela.": {
        "en": "Open a folder to create a new one inside it.", "es": "Abre una carpeta para crear otra dentro.",
        "fr": "Ouvrez un dossier pour en créer un autre dedans.", "de": "Öffne einen Ordner, um darin einen neuen zu erstellen.",
        "it": "Apri una cartella per crearne un'altra dentro.", "ja": "新しいフォルダーを作るには、まずフォルダーを開いてください。"},
    "Já existe um item chamado “{n}” nesta pasta.": {
        "en": "There is already an item called “{n}” in this folder.", "es": "Ya hay un elemento llamado “{n}” en esta carpeta.",
        "fr": "Il y a déjà un élément nommé « {n} » dans ce dossier.", "de": "In diesem Ordner gibt es bereits „{n}“.",
        "it": "Esiste già un elemento chiamato “{n}” in questa cartella.", "ja": "このフォルダーには既に「{n}」があります。"},
    "As pastas cadastradas não são apagadas por aqui. Pra tirar uma da biblioteca, use “Remover” na lista da esquerda (os arquivos continuam no PC).": {
        "en": "Library folders aren't deleted from here. To take one out of the library, use “Remove” in the list on the left (the files stay on your PC).",
        "es": "Las carpetas de la biblioteca no se eliminan desde aquí. Para quitar una, usa “Quitar” en la lista de la izquierda (los archivos siguen en el PC).",
        "fr": "Les dossiers de la bibliothèque ne sont pas supprimés ici. Pour en retirer un, utilisez « Retirer » dans la liste de gauche (les fichiers restent sur le PC).",
        "de": "Bibliotheksordner werden hier nicht gelöscht. Um einen aus der Bibliothek zu nehmen, nutze „Entfernen“ in der Liste links (die Dateien bleiben auf dem PC).",
        "it": "Le cartelle della libreria non si eliminano da qui. Per toglierne una, usa “Rimuovi” nell'elenco a sinistra (i file restano sul PC).",
        "ja": "ライブラリのフォルダーはここでは削除しません。ライブラリから外すには左の一覧の「削除」を使ってください (ファイルは PC に残ります)。"},
    "Nada para desfazer.": {"en": "Nothing to undo.", "es": "Nada que deshacer.", "fr": "Rien à annuler.",
                            "de": "Nichts rückgängig zu machen.", "it": "Niente da annullare.", "ja": "元に戻す操作はありません。"},
    "{n} itens selecionados": {"en": "{n} items selected", "es": "{n} elementos seleccionados",
                               "fr": "{n} éléments sélectionnés", "de": "{n} Elemente ausgewählt",
                               "it": "{n} elementi selezionati", "ja": "{n} 個の項目を選択中"},
    "Abrir juntos": {"en": "Open together", "es": "Abrir juntos", "fr": "Ouvrir ensemble", "de": "Zusammen öffnen",
                     "it": "Apri insieme", "ja": "まとめて開く"},
    "com {n} modelos": {"en": "with {n} models", "es": "con {n} modelos", "fr": "avec {n} modèles", "de": "mit {n} Modellen",
                        "it": "con {n} modelli", "ja": "モデル {n} 個"},
    "Não deu pra mandar “{n}” pra Lixeira.": {
        "en": "Couldn't move “{n}” to the Recycle Bin.", "es": "No se pudo enviar “{n}” a la Papelera.",
        "fr": "Impossible d'envoyer « {n} » à la Corbeille.", "de": "„{n}“ konnte nicht in den Papierkorb verschoben werden.",
        "it": "Impossibile spostare “{n}” nel Cestino.", "ja": "「{n}」をごみ箱に移動できませんでした。"},
    "{n}: não deu pra mandar pra Lixeira": {
        "en": "{n}: couldn't move to the Recycle Bin", "es": "{n}: no se pudo enviar a la Papelera",
        "fr": "{n} : impossible d'envoyer à la Corbeille", "de": "{n}: konnte nicht in den Papierkorb verschoben werden",
        "it": "{n}: impossibile spostare nel Cestino", "ja": "{n}: ごみ箱に移動できませんでした"},
    "não deu pra mandar o antigo pra Lixeira": {
        "en": "couldn't move the old one to the Recycle Bin", "es": "no se pudo enviar el anterior a la Papelera",
        "fr": "impossible d'envoyer l'ancien à la Corbeille", "de": "das alte konnte nicht in den Papierkorb",
        "it": "impossibile spostare il vecchio nel Cestino", "ja": "古いものをごみ箱に移動できませんでした"},
    "Restaure “{n}” pela Lixeira do Windows.": {
        "en": "Restore “{n}” from the Windows Recycle Bin.", "es": "Restaura “{n}” desde la Papelera de Windows.",
        "fr": "Restaurez « {n} » depuis la Corbeille de Windows.", "de": "Stelle „{n}“ über den Windows-Papierkorb wieder her.",
        "it": "Ripristina “{n}” dal Cestino di Windows.", "ja": "「{n}」は Windows のごみ箱から復元してください。"},
    "O que está chegando": {"en": "Incoming", "es": "El que llega", "fr": "Nouveau", "de": "Neu", "it": "In arrivo",
                            "ja": "新しいもの"},
    "O que já está lá": {"en": "Already there", "es": "El que ya está", "fr": "Existant", "de": "Vorhanden",
                         "it": "Già presente", "ja": "既存のもの"},
    "Abrir na próxima janela": {"en": "Open in the next pane", "es": "Abrir en el siguiente panel",
                                "fr": "Ouvrir dans le volet suivant", "de": "Im nächsten Bereich öffnen",
                                "it": "Apri nel riquadro successivo", "ja": "次のウィンドウで開く"},
    "{n} itens copiados. Use Colar (Ctrl+V) na pasta de destino.": {
        "en": "{n} items copied. Use Paste (Ctrl+V) in the destination folder.",
        "es": "{n} elementos copiados. Usa Pegar (Ctrl+V) en la carpeta de destino.",
        "fr": "{n} éléments copiés. Utilisez Coller (Ctrl+V) dans le dossier de destination.",
        "de": "{n} Elemente kopiert. Füge sie mit Einfügen (Strg+V) im Zielordner ein.",
        "it": "{n} elementi copiati. Usa Incolla (Ctrl+V) nella cartella di destinazione.",
        "ja": "{n} 個の項目をコピーしました。移動先のフォルダーで貼り付け (Ctrl+V) してください。"},
    "“{a}” copiado. Use Colar (Ctrl+V) na pasta de destino.": {
        "en": "“{a}” copied. Use Paste (Ctrl+V) in the destination folder.",
        "es": "“{a}” copiado. Usa Pegar (Ctrl+V) en la carpeta de destino.",
        "fr": "« {a} » copié. Utilisez Coller (Ctrl+V) dans le dossier de destination.",
        "de": "„{a}“ kopiert. Füge es mit Einfügen (Strg+V) im Zielordner ein.",
        "it": "“{a}” copiato. Usa Incolla (Ctrl+V) nella cartella di destinazione.",
        "ja": "「{a}」をコピーしました。移動先のフォルダーで貼り付け (Ctrl+V) してください。"},
    "{n} itens recortados. Use Colar (Ctrl+V) na pasta de destino.": {
        "en": "{n} items cut. Use Paste (Ctrl+V) in the destination folder.",
        "es": "{n} elementos cortados. Usa Pegar (Ctrl+V) en la carpeta de destino.",
        "fr": "{n} éléments coupés. Utilisez Coller (Ctrl+V) dans le dossier de destination.",
        "de": "{n} Elemente ausgeschnitten. Füge sie mit Einfügen (Strg+V) im Zielordner ein.",
        "it": "{n} elementi tagliati. Usa Incolla (Ctrl+V) nella cartella di destinazione.",
        "ja": "{n} 個の項目を切り取りました。移動先のフォルダーで貼り付け (Ctrl+V) してください。"},
    "“{a}” recortado. Use Colar (Ctrl+V) na pasta de destino.": {
        "en": "“{a}” cut. Use Paste (Ctrl+V) in the destination folder.",
        "es": "“{a}” cortado. Usa Pegar (Ctrl+V) en la carpeta de destino.",
        "fr": "« {a} » coupé. Utilisez Coller (Ctrl+V) dans le dossier de destination.",
        "de": "„{a}“ ausgeschnitten. Füge es mit Einfügen (Strg+V) im Zielordner ein.",
        "it": "“{a}” tagliato. Usa Incolla (Ctrl+V) nella cartella di destinazione.",
        "ja": "「{a}」を切り取りました。移動先のフォルダーで貼り付け (Ctrl+V) してください。"},
    "“{n}” é uma pasta da biblioteca e não pode ser movida.": {
        "en": "“{n}” is a library folder and can't be moved.", "es": "“{n}” es una carpeta de la biblioteca y no se puede mover.",
        "fr": "« {n} » est un dossier de la bibliothèque et ne peut pas être déplacé.",
        "de": "„{n}“ ist ein Bibliotheksordner und kann nicht verschoben werden.",
        "it": "“{n}” è una cartella della libreria e non può essere spostata.",
        "ja": "「{n}」はライブラリのフォルダーなので移動できません。"},
    "Não dá pra colocar “{n}” dentro dela mesma.": {
        "en": "“{n}” can't be put inside itself.", "es": "No se puede poner “{n}” dentro de sí misma.",
        "fr": "Impossible de mettre « {n} » dans lui-même.", "de": "„{n}“ kann nicht in sich selbst gelegt werden.",
        "it": "Non si può mettere “{n}” dentro se stessa.", "ja": "「{n}」を自分自身の中には入れられません。"},
    "Mudar a extensão pode fazer o arquivo não abrir mais. Mudar mesmo assim?": {
        "en": "Changing the extension may stop the file from opening. Change it anyway?",
        "es": "Cambiar la extensión puede hacer que el archivo no abra más. ¿Cambiarla de todos modos?",
        "fr": "Changer l'extension peut empêcher le fichier de s'ouvrir. La changer quand même ?",
        "de": "Wenn du die Endung änderst, lässt sich die Datei eventuell nicht mehr öffnen. Trotzdem ändern?",
        "it": "Cambiare l'estensione può impedire l'apertura del file. Cambiarla comunque?",
        "ja": "拡張子を変えるとファイルが開けなくなることがあります。変更しますか?"},
    "…e mais {n}": {"en": "…and {n} more", "es": "…y {n} más", "fr": "…et {n} de plus", "de": "…und {n} weitere",
                    "it": "…e altri {n}", "ja": "…ほか {n} 件"},
    "Alguns itens não deram certo:": {
        "en": "Some items didn't work:", "es": "Algunos elementos no funcionaron:", "fr": "Certains éléments ont échoué :",
        "de": "Einige Elemente haben nicht geklappt:", "it": "Alcuni elementi non sono riusciti:",
        "ja": "一部の項目で問題がありました:"},
    "Não foi possível criar a pasta:": {
        "en": "Couldn't create the folder:", "es": "No se pudo crear la carpeta:", "fr": "Impossible de créer le dossier :",
        "de": "Der Ordner konnte nicht erstellt werden:", "it": "Impossibile creare la cartella:",
        "ja": "フォルダーを作成できませんでした:"},
    "Não foi possível renomear:": {
        "en": "Couldn't rename:", "es": "No se pudo cambiar el nombre:", "fr": "Impossible de renommer :",
        "de": "Umbenennen nicht möglich:", "it": "Impossibile rinominare:", "ja": "名前を変更できませんでした:"},
    "Não foi possível extrair o arquivo:": {
        "en": "Couldn't extract the file:", "es": "No se pudo extraer el archivo:", "fr": "Impossible d'extraire le fichier :",
        "de": "Die Datei konnte nicht entpackt werden:", "it": "Impossibile estrarre il file:",
        "ja": "ファイルを展開できませんでした:"},

    # ---- atalhos do teclado (v1.7) ----
    "Atalhos do teclado": {"en": "Keyboard shortcuts", "es": "Atajos de teclado", "fr": "Raccourcis clavier", "de": "Tastenkürzel", "it": "Scorciatoie da tastiera", "ja": "キーボード ショートカット"},
    "Ver atalhos…": {"en": "Show shortcuts…", "es": "Ver atajos…", "fr": "Voir les raccourcis…", "de": "Kürzel anzeigen…", "it": "Mostra scorciatoie…", "ja": "ショートカットを表示…"},
    "Importar": {"en": "Import", "es": "Importar", "fr": "Importer", "de": "Importieren", "it": "Importa", "ja": "インポート"},
    "Exportar": {"en": "Export", "es": "Exportar", "fr": "Exporter", "de": "Exportieren", "it": "Esporta", "ja": "エクスポート"},
    "Desfazer / refazer": {"en": "Undo / redo", "es": "Deshacer / rehacer", "fr": "Annuler / rétablir", "de": "Rückgängig / wiederholen", "it": "Annulla / ripeti", "ja": "元に戻す / やり直し"},
    "Remover o objeto selecionado": {"en": "Remove the selected object", "es": "Quitar el objeto seleccionado", "fr": "Retirer l'objet sélectionné", "de": "Ausgewähltes Objekt entfernen", "it": "Rimuovi l'oggetto selezionato", "ja": "選択したオブジェクトを削除"},
    "Mover · girar · escalar": {"en": "Move · rotate · scale", "es": "Mover · girar · escalar", "fr": "Déplacer · pivoter · redimensionner", "de": "Verschieben · drehen · skalieren", "it": "Sposta · ruota · scala", "ja": "移動 · 回転 · 拡大縮小"},
    "Medir": {"en": "Measure", "es": "Medir", "fr": "Mesurer", "de": "Messen", "it": "Misura", "ja": "計測"},
    "Ajustar à tela": {"en": "Fit to screen", "es": "Ajustar a la pantalla", "fr": "Ajuster à l'écran", "de": "An Bildschirm anpassen", "it": "Adatta allo schermo", "ja": "画面に合わせる"},
    "Soltar a ferramenta": {"en": "Drop the current tool", "es": "Soltar la herramienta", "fr": "Lâcher l'outil", "de": "Werkzeug ablegen", "it": "Rilascia lo strumento", "ja": "ツールを解除"},
    "Botão esquerdo": {"en": "Left button", "es": "Botón izquierdo", "fr": "Bouton gauche", "de": "Linke Maustaste", "it": "Tasto sinistro", "ja": "左ボタン"},
    "Orbitar": {"en": "Orbit", "es": "Orbitar", "fr": "Orbiter", "de": "Orbit", "it": "Orbita", "ja": "回転表示"},
    "Botão direito": {"en": "Right button", "es": "Botón derecho", "fr": "Bouton droit", "de": "Rechte Maustaste", "it": "Tasto destro", "ja": "右ボタン"},
    "Menu (arrastar: deslocar)": {"en": "Menu (drag: pan)", "es": "Menú (arrastrar: desplazar)", "fr": "Menu (glisser : déplacer la vue)", "de": "Menü (ziehen: verschieben)", "it": "Menu (trascina: sposta vista)", "ja": "メニュー (ドラッグ: パン)"},
    "Roda do mouse": {"en": "Mouse wheel", "es": "Rueda del ratón", "fr": "Molette", "de": "Mausrad", "it": "Rotella del mouse", "ja": "マウスホイール"},
    "Zoom": {"en": "Zoom", "es": "Zoom", "fr": "Zoom", "de": "Zoom", "it": "Zoom", "ja": "ズーム"},
    "Copiar · recortar · colar": {"en": "Copy · cut · paste", "es": "Copiar · cortar · pegar", "fr": "Copier · couper · coller", "de": "Kopieren · ausschneiden · einfügen", "it": "Copia · taglia · incolla", "ja": "コピー · 切り取り · 貼り付け"},
    "Selecionar tudo": {"en": "Select all", "es": "Seleccionar todo", "fr": "Tout sélectionner", "de": "Alles auswählen", "it": "Seleziona tutto", "ja": "すべて選択"},
    "Ctrl / Shift + clique": {"en": "Ctrl / Shift + click", "es": "Ctrl / Shift + clic", "fr": "Ctrl / Maj + clic", "de": "Strg / Umschalt + Klick", "it": "Ctrl / Maiusc + clic", "ja": "Ctrl / Shift + クリック"},
    "Selecionar vários": {"en": "Select several", "es": "Seleccionar varios", "fr": "Sélectionner plusieurs", "de": "Mehrere auswählen", "it": "Seleziona più elementi", "ja": "複数選択"},
    "Enter · duplo clique": {"en": "Enter · double-click", "es": "Enter · doble clic", "fr": "Entrée · double-clic", "de": "Enter · Doppelklick", "it": "Invio · doppio clic", "ja": "Enter · ダブルクリック"},
    "Backspace": {"en": "Backspace", "es": "Retroceso", "fr": "Retour arrière", "de": "Rücktaste", "it": "Backspace", "ja": "Backspace"},
    "Voltar uma pasta": {"en": "Go up one folder", "es": "Subir una carpeta", "fr": "Remonter d'un dossier", "de": "Einen Ordner zurück", "it": "Torna indietro di una cartella", "ja": "1 つ上のフォルダーへ"},
    "Nova aba · fechar aba": {"en": "New tab · close tab", "es": "Nueva pestaña · cerrar pestaña", "fr": "Nouvel onglet · fermer l'onglet", "de": "Neuer Tab · Tab schließen", "it": "Nuova scheda · chiudi scheda", "ja": "新しいタブ · タブを閉じる"},
    "Próxima janela": {"en": "Next pane", "es": "Siguiente panel", "fr": "Volet suivant", "de": "Nächster Bereich", "it": "Riquadro successivo", "ja": "次のウィンドウ"},
    "Ctrl + clique na pasta": {"en": "Ctrl + click a folder", "es": "Ctrl + clic en la carpeta", "fr": "Ctrl + clic sur le dossier", "de": "Strg + Klick auf Ordner", "it": "Ctrl + clic sulla cartella", "ja": "フォルダーを Ctrl + クリック"},
    "Arrastar · Ctrl + arrastar": {"en": "Drag · Ctrl + drag", "es": "Arrastrar · Ctrl + arrastrar", "fr": "Glisser · Ctrl + glisser", "de": "Ziehen · Strg + ziehen", "it": "Trascina · Ctrl + trascina", "ja": "ドラッグ · Ctrl + ドラッグ"},
    "Mover · copiar": {"en": "Move · copy", "es": "Mover · copiar", "fr": "Déplacer · copier", "de": "Verschieben · kopieren", "it": "Sposta · copia", "ja": "移動 · コピー"},
    "Dois cliques na aba": {"en": "Double-click the tab", "es": "Doble clic en la pestaña", "fr": "Double-clic sur l'onglet", "de": "Doppelklick auf den Tab", "it": "Doppio clic sulla scheda", "ja": "タブをダブルクリック"},
    "Janela em tela cheia": {"en": "Pane fills the screen", "es": "Panel a pantalla completa", "fr": "Volet en plein écran", "de": "Bereich füllt alles aus", "it": "Riquadro a tutto schermo", "ja": "ウィンドウを最大化"},
    "Ctrl + roda do mouse": {"en": "Ctrl + mouse wheel", "es": "Ctrl + rueda del ratón", "fr": "Ctrl + molette", "de": "Strg + Mausrad", "it": "Ctrl + rotella del mouse", "ja": "Ctrl + マウスホイール"},
    "Tamanho das miniaturas": {"en": "Thumbnail size", "es": "Tamaño de las miniaturas", "fr": "Taille des miniatures", "de": "Miniaturgröße", "it": "Dimensione miniature", "ja": "サムネイルのサイズ"},

    # ---- aviso de atualização (v1.8.1) ----
    "Procurando atualizações…": {"en": "Checking for updates…", "es": "Buscando actualizaciones…", "fr": "Recherche de mises à jour…", "de": "Suche nach Updates…", "it": "Ricerca aggiornamenti…", "ja": "アップデートを確認中…"},
    "Atualizações": {"en": "Updates", "es": "Actualizaciones", "fr": "Mises à jour", "de": "Updates", "it": "Aggiornamenti", "ja": "アップデート"},
    "Procurar atualizações ao abrir": {"en": "Check for updates on startup", "es": "Buscar actualizaciones al abrir", "fr": "Rechercher les mises à jour au démarrage", "de": "Beim Start nach Updates suchen", "it": "Cerca aggiornamenti all'avvio", "ja": "起動時にアップデートを確認"},
    "Procurar agora": {"en": "Check now", "es": "Buscar ahora", "fr": "Rechercher maintenant", "de": "Jetzt suchen", "it": "Cerca ora", "ja": "今すぐ確認"},
    "Versão instalada: {v}. O {nome} só consulta o GitHub para ver se há versão nova; nenhum dado seu é enviado.": {
        "en": "Installed version: {v}. {nome} only asks GitHub whether there is a newer version; none of your data is sent.",
        "es": "Versión instalada: {v}. {nome} solo consulta GitHub para ver si hay una versión nueva; no se envía ningún dato tuyo.",
        "fr": "Version installée : {v}. {nome} interroge seulement GitHub pour savoir s'il existe une nouvelle version ; aucune de vos données n'est envoyée.",
        "de": "Installierte Version: {v}. {nome} fragt nur bei GitHub nach, ob es eine neue Version gibt; es werden keine Daten von dir gesendet.",
        "it": "Versione installata: {v}. {nome} chiede solo a GitHub se c'è una nuova versione; nessun tuo dato viene inviato.",
        "ja": "インストール済みのバージョン: {v}。{nome} は新しいバージョンがあるかを GitHub に確認するだけで、あなたのデータは送信されません。"},
    "Não foi possível procurar atualizações agora. Confira a internet e tente de novo.": {
        "en": "Couldn't check for updates right now. Check your internet connection and try again.",
        "es": "No se pudieron buscar actualizaciones ahora. Revisa tu conexión a internet e inténtalo de nuevo.",
        "fr": "Impossible de rechercher les mises à jour pour le moment. Vérifiez votre connexion internet et réessayez.",
        "de": "Updates konnten gerade nicht gesucht werden. Prüfe deine Internetverbindung und versuche es erneut.",
        "it": "Impossibile cercare aggiornamenti ora. Controlla la connessione a internet e riprova.",
        "ja": "現在アップデートを確認できません。インターネット接続を確認して、もう一度お試しください。"},
    "O {nome} {v} já está disponível (você tem a {atual}).": {
        "en": "{nome} {v} is available (you have {atual}).", "es": "{nome} {v} ya está disponible (tienes la {atual}).",
        "fr": "{nome} {v} est disponible (vous avez la {atual}).", "de": "{nome} {v} ist verfügbar (du hast {atual}).",
        "it": "{nome} {v} è disponibile (hai la {atual}).", "ja": "{nome} {v} が利用できます (現在のバージョンは {atual})。"},
    "Baixar": {"en": "Download", "es": "Descargar", "fr": "Télécharger", "de": "Herunterladen", "it": "Scarica", "ja": "ダウンロード"},
    "Agora não": {"en": "Not now", "es": "Ahora no", "fr": "Pas maintenant", "de": "Nicht jetzt", "it": "Non ora", "ja": "今はしない"},
    "Você já está com a versão mais nova ({v}).": {
        "en": "You already have the latest version ({v}).", "es": "Ya tienes la versión más reciente ({v}).",
        "fr": "Vous avez déjà la dernière version ({v}).", "de": "Du hast bereits die neueste Version ({v}).",
        "it": "Hai già la versione più recente ({v}).", "ja": "すでに最新バージョン ({v}) です。"},
    "{nome} {v} disponível · Baixar": {
        "en": "{nome} {v} available · Download", "es": "{nome} {v} disponible · Descargar",
        "fr": "{nome} {v} disponible · Télécharger", "de": "{nome} {v} verfügbar · Herunterladen",
        "it": "{nome} {v} disponibile · Scarica", "ja": "{nome} {v} が利用可能 · ダウンロード"},

    # ---- biblioteca e visualizador novos (v1.9) ----
    "Ocupam {p}% da mesa ({m})": {"en": "Take up {p}% of the plate ({m})", "es": "Ocupan el {p}% de la cama ({m})", "fr": "Occupent {p}% du plateau ({m})", "de": "Belegen {p}% der Druckplatte ({m})", "it": "Occupano il {p}% del piatto ({m})", "ja": "プレートの {p}% を使用 ({m})"},
    "Recentes": {"en": "Recent", "es": "Recientes", "fr": "Récents", "de": "Zuletzt verwendet", "it": "Recenti", "ja": "最近使用"},
    "Modelos abertos por último (Ctrl + clique: em nova aba)": {"en": "Models opened most recently (Ctrl + click: in a new tab)", "es": "Modelos abiertos por última vez (Ctrl + clic: en una pestaña nueva)", "fr": "Derniers modèles ouverts (Ctrl + clic : dans un nouvel onglet)", "de": "Zuletzt geöffnete Modelle (Strg + Klick: in neuem Tab)", "it": "Ultimi modelli aperti (Ctrl + clic: in una nuova scheda)", "ja": "最近開いたモデル (Ctrl + クリック: 新しいタブで)"},
    "Botão direito numa pasta → Fixar em Favoritos": {"en": "Right-click a folder → Pin to Favorites", "es": "Clic derecho en una carpeta → Fijar en Favoritos", "fr": "Clic droit sur un dossier → Épingler aux favoris", "de": "Rechtsklick auf einen Ordner → An Favoriten anheften", "it": "Clic destro su una cartella → Aggiungi ai Preferiti", "ja": "フォルダーを右クリック → お気に入りに固定"},
    "Ctrl + clique: abre na próxima janela": {"en": "Ctrl + click: opens in the next pane", "es": "Ctrl + clic: abre en el siguiente panel", "fr": "Ctrl + clic : ouvre dans le volet suivant", "de": "Strg + Klick: öffnet im nächsten Bereich", "it": "Ctrl + clic: apre nel riquadro successivo", "ja": "Ctrl + クリック: 次のウィンドウで開く"},
    "Remover a pasta selecionada da biblioteca (os arquivos não são apagados)": {"en": "Remove the selected folder from the library (files are not deleted)", "es": "Quitar la carpeta seleccionada de la biblioteca (los archivos no se eliminan)", "fr": "Retirer le dossier sélectionné de la bibliothèque (les fichiers ne sont pas supprimés)", "de": "Ausgewählten Ordner aus der Bibliothek entfernen (Dateien werden nicht gelöscht)", "it": "Rimuovi la cartella selezionata dalla libreria (i file non vengono eliminati)", "ja": "選択したフォルダーをライブラリから外す (ファイルは削除されません)"},
    "Novo": {"en": "New", "es": "Nuevo", "fr": "Nouveau", "de": "Neu", "it": "Nuovo", "ja": "新規"},
    "Ordenar": {"en": "Sort", "es": "Ordenar", "fr": "Trier", "de": "Sortieren", "it": "Ordina", "ja": "並べ替え"},
    "Exibir": {"en": "View", "es": "Ver", "fr": "Affichage", "de": "Ansicht", "it": "Visualizza", "ja": "表示"},
    "Abrir no fatiador": {"en": "Open in slicer", "es": "Abrir en el laminador", "fr": "Ouvrir dans le trancheur", "de": "Im Slicer öffnen", "it": "Apri nello slicer", "ja": "スライサーで開く"},
    "Remover dos Favoritos": {"en": "Remove from Favorites", "es": "Quitar de Favoritos", "fr": "Retirer des favoris", "de": "Aus Favoriten entfernen", "it": "Rimuovi dai Preferiti", "ja": "お気に入りから削除"},
    "{n} itens": {"en": "{n} items", "es": "{n} elementos", "fr": "{n} éléments", "de": "{n} Elemente", "it": "{n} elementi", "ja": "{n} 個の項目"},
    "1 item": {"en": "1 item", "es": "1 elemento", "fr": "1 élément", "de": "1 Element", "it": "1 elemento", "ja": "1 個の項目"},
    "Painel de detalhes": {"en": "Details pane", "es": "Panel de detalles", "fr": "Volet des détails", "de": "Detailbereich", "it": "Riquadro dettagli", "ja": "詳細ウィンドウ"},
    "Dois cliques ou arraste para a mesa   ·   Botão direito: mais opções": {"en": "Double-click or drag onto the plate   ·   Right-click: more options", "es": "Doble clic o arrastra a la cama   ·   Clic derecho: más opciones", "fr": "Double-clic ou glisser sur le plateau   ·   Clic droit : plus d'options", "de": "Doppelklick oder auf die Platte ziehen   ·   Rechtsklick: weitere Optionen", "it": "Doppio clic o trascina sul piatto   ·   Clic destro: altre opzioni", "ja": "ダブルクリックまたはプレートにドラッグ   ·   右クリック: その他"},
    "Salvar a mesa como STL ou imagem": {"en": "Save the plate as STL or an image", "es": "Guardar la cama como STL o imagen", "fr": "Enregistrer le plateau en STL ou en image", "de": "Platte als STL oder Bild speichern", "it": "Salva il piatto come STL o immagine", "ja": "プレートを STL または画像で保存"},
    "Salvar imagem PNG…": {"en": "Save PNG image…", "es": "Guardar imagen PNG…", "fr": "Enregistrer une image PNG…", "de": "PNG-Bild speichern…", "it": "Salva immagine PNG…", "ja": "PNG 画像を保存…"},
    "Informações do modelo": {"en": "Model info", "es": "Información del modelo", "fr": "Infos du modèle", "de": "Modellinfos", "it": "Informazioni sul modello", "ja": "モデル情報"},
    "Desmarque uma peça para escondê-la na mesa": {"en": "Uncheck a part to hide it on the plate", "es": "Desmarca una pieza para ocultarla en la cama", "fr": "Décochez une pièce pour la masquer sur le plateau", "de": "Haken entfernen, um ein Teil auf der Platte auszublenden", "it": "Deseleziona un pezzo per nasconderlo sul piatto", "ja": "チェックを外すとプレート上で非表示になります"},
    "Ocupação da mesa": {"en": "Plate usage", "es": "Ocupación de la cama", "fr": "Occupation du plateau", "de": "Plattenbelegung", "it": "Occupazione del piatto", "ja": "プレートの使用状況"},
    "Coloca uma cópia da peça selecionada na mesa": {"en": "Puts a copy of the selected part on the plate", "es": "Pone una copia de la pieza seleccionada en la cama", "fr": "Place une copie de la pièce sélectionnée sur le plateau", "de": "Legt eine Kopie des ausgewählten Teils auf die Platte", "it": "Mette una copia del pezzo selezionato sul piatto", "ja": "選択したパーツのコピーをプレートに置きます"},
    "Abrir a Biblioteca completa": {"en": "Open the full Library", "es": "Abrir la Biblioteca completa", "fr": "Ouvrir la bibliothèque complète", "de": "Ganze Bibliothek öffnen", "it": "Apri la Libreria completa", "ja": "ライブラリ全体を開く"},
    "Cor dos modelos": {"en": "Model color", "es": "Color de los modelos", "fr": "Couleur des modèles", "de": "Modellfarbe", "it": "Colore dei modelli", "ja": "モデルの色"},
    "Outra cor…": {"en": "Another color…", "es": "Otro color…", "fr": "Autre couleur…", "de": "Andere Farbe…", "it": "Altro colore…", "ja": "その他の色…"},
    "Mesa da impressora": {"en": "Printer plate", "es": "Cama de la impresora", "fr": "Plateau de l'imprimante", "de": "Druckplatte", "it": "Piatto della stampante", "ja": "プリンターのプレート"},
    "Minha impressora": {"en": "My printer", "es": "Mi impresora", "fr": "Mon imprimante", "de": "Mein Drucker", "it": "La mia stampante", "ja": "マイプリンター"},
    "Voltar ao padrão": {"en": "Reset to default", "es": "Restablecer", "fr": "Rétablir les valeurs par défaut", "de": "Auf Standard zurücksetzen", "it": "Ripristina predefiniti", "ja": "既定に戻す"},
    "Cor, modo de exibição e mesa voltam como vieram no programa": {"en": "Color, display mode and plate go back to how the app came", "es": "El color, el modo de vista y la cama vuelven a como venían", "fr": "La couleur, l'affichage et le plateau reviennent à l'origine", "de": "Farbe, Ansicht und Platte werden auf die Werkseinstellung gesetzt", "it": "Colore, visualizzazione e piatto tornano come all'inizio", "ja": "色・表示モード・プレートを初期状態に戻します"},
    "Usar como visualizador padrão": {"en": "Use as default viewer", "es": "Usar como visor predeterminado", "fr": "Utiliser comme visionneuse par défaut", "de": "Als Standardbetrachter verwenden", "it": "Usa come visualizzatore predefinito", "ja": "既定のビューアーにする"},
    "Avançar": {"en": "Forward", "es": "Adelante", "fr": "Suivant", "de": "Vorwärts", "it": "Avanti", "ja": "進む"},
    "Pasta de cima": {"en": "Up one folder", "es": "Carpeta superior", "fr": "Dossier parent", "de": "Übergeordneter Ordner", "it": "Cartella superiore", "ja": "1 つ上のフォルダー"},
    "A pasta “{n}” não existe mais.": {"en": "The folder “{n}” no longer exists.", "es": "La carpeta “{n}” ya no existe.", "fr": "Le dossier « {n} » n'existe plus.", "de": "Der Ordner „{n}“ existiert nicht mehr.", "it": "La cartella “{n}” non esiste più.", "ja": "フォルダー「{n}」はもうありません。"},
    "Essa pasta não está mais na biblioteca.": {"en": "That folder is no longer in the library.", "es": "Esa carpeta ya no está en la biblioteca.", "fr": "Ce dossier n'est plus dans la bibliothèque.", "de": "Dieser Ordner ist nicht mehr in der Bibliothek.", "it": "Quella cartella non è più nella libreria.", "ja": "そのフォルダーはライブラリにありません。"},
    "{n} selecionados": {"en": "{n} selected", "es": "{n} seleccionados", "fr": "{n} sélectionnés", "de": "{n} ausgewählt", "it": "{n} selezionati", "ja": "{n} 個を選択"},
    "1 selecionado": {"en": "1 selected", "es": "1 seleccionado", "fr": "1 sélectionné", "de": "1 ausgewählt", "it": "1 selezionato", "ja": "1 個を選択"},
    "Nome": {"en": "Name", "es": "Nombre", "fr": "Nom", "de": "Name", "it": "Nome", "ja": "名前"},
    "Data de modificação": {"en": "Date modified", "es": "Fecha de modificación", "fr": "Date de modification", "de": "Änderungsdatum", "it": "Data di modifica", "ja": "更新日時"},
    "Tipo": {"en": "Type", "es": "Tipo", "fr": "Type", "de": "Typ", "it": "Tipo", "ja": "種類"},
    "Crescente": {"en": "Ascending", "es": "Ascendente", "fr": "Croissant", "de": "Aufsteigend", "it": "Crescente", "ja": "昇順"},
    "Decrescente": {"en": "Descending", "es": "Descendente", "fr": "Décroissant", "de": "Absteigend", "it": "Decrescente", "ja": "降順"},
    "Pasta": {"en": "Folder", "es": "Carpeta", "fr": "Dossier", "de": "Ordner", "it": "Cartella", "ja": "フォルダー"},
    "Peças na mesa": {"en": "Parts on the plate", "es": "Piezas en la cama", "fr": "Pièces sur le plateau", "de": "Teile auf der Platte", "it": "Pezzi sul piatto", "ja": "プレート上のパーツ"},
    "Biblioteca rápida": {"en": "Quick library", "es": "Biblioteca rápida", "fr": "Bibliothèque rapide", "de": "Schnellbibliothek", "it": "Libreria rapida", "ja": "クイックライブラリ"},
    "Aparência": {"en": "Appearance", "es": "Apariencia", "fr": "Apparence", "de": "Darstellung", "it": "Aspetto", "ja": "外観"},
    "{i} de {n} peças na mesa": {"en": "{i} of {n} parts on the plate", "es": "{i} de {n} piezas en la cama", "fr": "{i} sur {n} pièces sur le plateau", "de": "{i} von {n} Teilen auf der Platte", "it": "{i} di {n} pezzi sul piatto", "ja": "プレート上の {n} 個中 {i} 個目"},
    "Manda as peças da mesa, já posicionadas, para o fatiador escolhido em Configurações": {"en": "Sends the parts on the plate, already placed, to the slicer chosen in Settings", "es": "Envía las piezas de la cama, ya colocadas, al laminador elegido en Configuración", "fr": "Envoie les pièces du plateau, déjà placées, au trancheur choisi dans les Paramètres", "de": "Schickt die platzierten Teile an den in den Einstellungen gewählten Slicer", "it": "Invia i pezzi del piatto, già posizionati, allo slicer scelto nelle Impostazioni", "ja": "配置済みのパーツを、設定で選んだスライサーに送ります"},
    "Nome da mesa": {"en": "Plate name", "es": "Nombre de la cama", "fr": "Nom du plateau", "de": "Name der Platte", "it": "Nome del piatto", "ja": "プレート名"},
    "Favoritos": {"en": "Favorites", "es": "Favoritos", "fr": "Favoris", "de": "Favoriten", "it": "Preferiti", "ja": "お気に入り"},
    "Pastas da biblioteca": {"en": "Library folders", "es": "Carpetas de la biblioteca", "fr": "Dossiers de la bibliothèque", "de": "Bibliotheksordner", "it": "Cartelle della libreria", "ja": "ライブラリのフォルダー"},
    "Fixar em Favoritos": {"en": "Pin to Favorites", "es": "Fijar en Favoritos", "fr": "Épingler aux favoris", "de": "An Favoriten anheften", "it": "Aggiungi ai Preferiti", "ja": "お気に入りに固定"},
    "Remover da biblioteca": {"en": "Remove from library", "es": "Quitar de la biblioteca", "fr": "Retirer de la bibliothèque", "de": "Aus der Bibliothek entfernen", "it": "Rimuovi dalla libreria", "ja": "ライブラリから外す"},
    "Nenhum objeto selecionado": {"en": "No object selected", "es": "Ningún objeto seleccionado", "fr": "Aucun objet sélectionné", "de": "Kein Objekt ausgewählt", "it": "Nessun oggetto selezionato", "ja": "オブジェクトが選択されていません"},
    "Mesa vazia": {"en": "Empty plate", "es": "Cama vacía", "fr": "Plateau vide", "de": "Leere Platte", "it": "Piatto vuoto", "ja": "プレートは空です"},
    "Arquivo": {"en": "File", "es": "Archivo", "fr": "Fichier", "de": "Datei", "it": "File", "ja": "ファイル"},
    "Tamanho original": {"en": "Original size", "es": "Tamaño original", "fr": "Taille d'origine", "de": "Originalgröße", "it": "Dimensione originale", "ja": "元のサイズ"},
    "1 peça": {"en": "1 part", "es": "1 pieza", "fr": "1 pièce", "de": "1 Teil", "it": "1 pezzo", "ja": "パーツ 1 個"},
    "{n} peças": {"en": "{n} parts", "es": "{n} piezas", "fr": "{n} pièces", "de": "{n} Teile", "it": "{n} pezzi", "ja": "パーツ {n} 個"},
    "Seus modelos": {"en": "Your models", "es": "Tus modelos", "fr": "Vos modèles", "de": "Deine Modelle", "it": "I tuoi modelli", "ja": "あなたのモデル"},
    "Dois cliques ou arraste para a mesa": {"en": "Double-click or drag onto the plate", "es": "Doble clic o arrastra a la cama", "fr": "Double-clic ou glisser sur le plateau", "de": "Doppelklick oder auf die Platte ziehen", "it": "Doppio clic o trascina sul piatto", "ja": "ダブルクリックまたはプレートにドラッグ"},
    "Cores e mesa": {"en": "Colors and plate", "es": "Colores y cama", "fr": "Couleurs et plateau", "de": "Farben und Platte", "it": "Colori e piatto", "ja": "色とプレート"},
    "Vale para todos os modelos": {"en": "Applies to all models", "es": "Se aplica a todos los modelos", "fr": "S'applique à tous les modèles", "de": "Gilt für alle Modelle", "it": "Vale per tutti i modelli", "ja": "すべてのモデルに適用"},
    "Voltar · avançar": {"en": "Back · forward", "es": "Atrás · adelante", "fr": "Précédent · suivant", "de": "Zurück · vorwärts", "it": "Indietro · avanti", "ja": "戻る · 進む"},
    "Exportar {f}": {"en": "Export {f}", "es": "Exportar {f}", "fr": "Exporter en {f}", "de": "{f} exportieren", "it": "Esporta {f}", "ja": "{f} をエクスポート"},
    "Arquivos {f}": {"en": "{f} files", "es": "Archivos {f}", "fr": "Fichiers {f}", "de": "{f}-Dateien", "it": "File {f}", "ja": "{f} ファイル"},
    "Salvar a mesa em STL, 3MF, OBJ ou PLY": {"en": "Save the plate as STL, 3MF, OBJ or PLY", "es": "Guardar la cama en STL, 3MF, OBJ o PLY", "fr": "Enregistrer le plateau en STL, 3MF, OBJ ou PLY", "de": "Platte als STL, 3MF, OBJ oder PLY speichern", "it": "Salva il piatto in STL, 3MF, OBJ o PLY", "ja": "プレートを STL・3MF・OBJ・PLY で保存"},
    "Tirar print da mesa (PNG)…": {"en": "Take a screenshot of the plate (PNG)…", "es": "Capturar la cama (PNG)…", "fr": "Capturer le plateau (PNG)…", "de": "Bildschirmfoto der Platte (PNG)…", "it": "Cattura il piatto (PNG)…", "ja": "プレートのスクリーンショット (PNG)…"},
    "Mostrar ou esconder o painel de detalhes (Alt+Shift+P)": {"en": "Show or hide the details pane (Alt+Shift+P)", "es": "Mostrar u ocultar el panel de detalles (Alt+Shift+P)", "fr": "Afficher ou masquer le volet de détails (Alt+Shift+P)", "de": "Detailbereich ein- oder ausblenden (Alt+Shift+P)", "it": "Mostra o nascondi il riquadro dei dettagli (Alt+Shift+P)", "ja": "詳細ペインの表示／非表示 (Alt+Shift+P)"},
    "Cada peça num arquivo": {"en": "Each part in its own file", "es": "Cada pieza en un archivo", "fr": "Chaque pièce dans un fichier", "de": "Jedes Teil in eine eigene Datei", "it": "Ogni pezzo in un file", "ja": "パーツごとに別ファイル"},
    "Ctrl + clique · Ctrl+A": {"en": "Ctrl + click · Ctrl+A", "es": "Ctrl + clic · Ctrl+A", "fr": "Ctrl + clic · Ctrl+A", "de": "Strg + Klick · Strg+A", "it": "Ctrl + clic · Ctrl+A", "ja": "Ctrl + クリック · Ctrl+A"},
    "Ctrl+Shift+S · Ctrl+J": {"en": "Ctrl+Shift+S · Ctrl+J", "es": "Ctrl+Shift+S · Ctrl+J", "fr": "Ctrl+Shift+S · Ctrl+J", "de": "Strg+Umschalt+S · Strg+J", "it": "Ctrl+Shift+S · Ctrl+J", "ja": "Ctrl+Shift+S · Ctrl+J"},
    "Desmarque uma peça para escondê-la na mesa. Ctrl + clique seleciona várias.": {"en": "Uncheck a part to hide it on the plate. Ctrl + click selects several.", "es": "Desmarca una pieza para ocultarla en la cama. Ctrl + clic selecciona varias.", "fr": "Décochez une pièce pour la masquer sur le plateau. Ctrl + clic en sélectionne plusieurs.", "de": "Teil abwählen, um es auf der Platte auszublenden. Strg + Klick wählt mehrere aus.", "it": "Deseleziona un pezzo per nasconderlo sul piatto. Ctrl + clic ne seleziona diversi.", "ja": "チェックを外すとプレート上で非表示。Ctrl + クリックで複数選択。"},
    "Escolha a pasta para salvar as peças": {"en": "Choose the folder to save the parts", "es": "Elige la carpeta para guardar las piezas", "fr": "Choisissez le dossier où enregistrer les pièces", "de": "Ordner zum Speichern der Teile wählen", "it": "Scegli la cartella in cui salvare i pezzi", "ja": "パーツを保存するフォルダーを選択"},
    "Esta peça é uma parte só: não há o que separar.": {"en": "This part is a single piece: there is nothing to split.", "es": "Esta pieza es una sola parte: no hay nada que separar.", "fr": "Cette pièce est d'un seul tenant : rien à séparer.", "de": "Dieses Teil ist ein einziges Stück: nichts zu trennen.", "it": "Questo pezzo è unico: non c'è niente da separare.", "ja": "このパーツは一体です。分割するものはありません。"},
    "Este modelo tem {n} partes soltas. Separar todas pode deixar o programa lento. Separar mesmo assim?": {"en": "This model has {n} loose parts. Splitting them all may slow the program down. Split anyway?", "es": "Este modelo tiene {n} partes sueltas. Separarlas todas puede ralentizar el programa. ¿Separar de todos modos?", "fr": "Ce modèle a {n} parties séparées. Tout séparer peut ralentir le programme. Séparer quand même ?", "de": "Dieses Modell hat {n} lose Teile. Alle zu trennen kann das Programm verlangsamen. Trotzdem trennen?", "it": "Questo modello ha {n} parti separate. Separarle tutte può rallentare il programma. Separare comunque?", "ja": "このモデルには {n} 個の独立したパーツがあります。すべて分割すると動作が重くなる場合があります。分割しますか？"},
    "Face na mesa": {"en": "Lay face on plate", "es": "Cara sobre la cama", "fr": "Face sur le plateau", "de": "Fläche auf die Platte", "it": "Faccia sul piatto", "ja": "面をプレートに"},
    "Face na mesa: clique numa face da peça": {"en": "Lay face on plate: click a face of the part", "es": "Cara sobre la cama: haz clic en una cara de la pieza", "fr": "Face sur le plateau : cliquez sur une face de la pièce", "de": "Fläche auf die Platte: auf eine Fläche des Teils klicken", "it": "Faccia sul piatto: clicca una faccia del pezzo", "ja": "面をプレートに：パーツの面をクリック"},
    "Fechar": {"en": "Close", "es": "Cerrar", "fr": "Fermer", "de": "Schließen", "it": "Chiudi", "ja": "閉じる"},
    "Juntar": {"en": "Merge", "es": "Unir", "fr": "Fusionner", "de": "Zusammenfügen", "it": "Unisci", "ja": "結合"},
    "Juntar peças selecionadas": {"en": "Merge selected parts", "es": "Unir piezas seleccionadas", "fr": "Fusionner les pièces sélectionnées", "de": "Ausgewählte Teile zusammenfügen", "it": "Unisci i pezzi selezionati", "ja": "選択したパーツを結合"},
    "Juntar peças selecionadas ({n})": {"en": "Merge selected parts ({n})", "es": "Unir piezas seleccionadas ({n})", "fr": "Fusionner les pièces sélectionnées ({n})", "de": "Ausgewählte Teile zusammenfügen ({n})", "it": "Unisci i pezzi selezionati ({n})", "ja": "選択したパーツを結合 ({n})"},
    "Parte {n}": {"en": "Part {n}", "es": "Parte {n}", "fr": "Partie {n}", "de": "Teil {n}", "it": "Parte {n}", "ja": "パーツ {n}"},
    "Peças juntas ({n})": {"en": "Merged parts ({n})", "es": "Piezas unidas ({n})", "fr": "Pièces fusionnées ({n})", "de": "Zusammengefügte Teile ({n})", "it": "Pezzi uniti ({n})", "ja": "結合したパーツ ({n})"},
    "Selecionar todas": {"en": "Select all", "es": "Seleccionar todas", "fr": "Tout sélectionner", "de": "Alle auswählen", "it": "Seleziona tutti", "ja": "すべて選択"},
    "Selecionar várias peças · todas": {"en": "Select several parts · all", "es": "Seleccionar varias piezas · todas", "fr": "Sélectionner plusieurs pièces · toutes", "de": "Mehrere Teile auswählen · alle", "it": "Seleziona più pezzi · tutti", "ja": "複数のパーツを選択 · すべて"},
    "Selecione duas ou mais peças com Ctrl + clique para juntar.": {"en": "Select two or more parts with Ctrl + click to merge them.", "es": "Selecciona dos o más piezas con Ctrl + clic para unirlas.", "fr": "Sélectionnez deux pièces ou plus avec Ctrl + clic pour les fusionner.", "de": "Wähle zwei oder mehr Teile mit Strg + Klick aus, um sie zusammenzufügen.", "it": "Seleziona due o più pezzi con Ctrl + clic per unirli.", "ja": "Ctrl + クリックで 2 つ以上のパーツを選択してください。"},
    "Separado em {n} peças. Clique numa delas para mover sozinha.": {"en": "Split into {n} parts. Click one to move it on its own.", "es": "Separado en {n} piezas. Haz clic en una para moverla sola.", "fr": "Séparé en {n} pièces. Cliquez sur l'une pour la déplacer seule.", "de": "In {n} Teile getrennt. Klicke auf eines, um es einzeln zu bewegen.", "it": "Separato in {n} pezzi. Clicca su uno per spostarlo da solo.", "ja": "{n} 個のパーツに分割しました。クリックすると個別に動かせます。"},
    "Separar": {"en": "Split", "es": "Separar", "fr": "Séparer", "de": "Trennen", "it": "Separa", "ja": "分割"},
    "Separar em partes": {"en": "Split into parts", "es": "Separar en partes", "fr": "Séparer en pièces", "de": "In Teile trennen", "it": "Separa in parti", "ja": "パーツに分割"},
    "Separar em partes · juntar peças": {"en": "Split into parts · merge parts", "es": "Separar en partes · unir piezas", "fr": "Séparer en pièces · fusionner", "de": "In Teile trennen · zusammenfügen", "it": "Separa in parti · unisci pezzi", "ja": "パーツに分割 · 結合"},
    "Somente as selecionadas ({n})": {"en": "Only the selected ones ({n})", "es": "Solo las seleccionadas ({n})", "fr": "Seulement les sélectionnées ({n})", "de": "Nur die ausgewählten ({n})", "it": "Solo quelli selezionati ({n})", "ja": "選択したもののみ ({n})"},
    "{nome} · parte {n}": {"en": "{nome} · part {n}", "es": "{nome} · parte {n}", "fr": "{nome} · partie {n}", "de": "{nome} · Teil {n}", "it": "{nome} · parte {n}", "ja": "{nome} · パーツ {n}"},
    "{n} arquivos salvos em {p}": {"en": "{n} files saved in {p}", "es": "{n} archivos guardados en {p}", "fr": "{n} fichiers enregistrés dans {p}", "de": "{n} Dateien gespeichert in {p}", "it": "{n} file salvati in {p}", "ja": "{n} 個のファイルを {p} に保存しました"},
    "“{nome}” tem {n} partes soltas": {"en": "“{nome}” has {n} loose parts", "es": "“{nome}” tiene {n} partes sueltas", "fr": "« {nome} » a {n} parties séparées", "de": "„{nome}“ hat {n} lose Teile", "it": "“{nome}” ha {n} parti separate", "ja": "「{nome}」には {n} 個の独立したパーツがあります"},
    "Esquerdo na peça: mover   ·   Direito: girar a mesa (clique: menu)   ·   Meio ou Shift: deslocar   ·   Roda: zoom   ·   F: ajustar à tela": {"en": "Left on a part: move   ·   Right: rotate the plate (click: menu)   ·   Middle or Shift: pan   ·   Wheel: zoom   ·   F: fit to screen", "es": "Izquierdo en la pieza: mover   ·   Derecho: girar la cama (clic: menú)   ·   Central o Shift: desplazar   ·   Rueda: zoom   ·   F: ajustar a la pantalla", "fr": "Gauche sur une pièce : déplacer   ·   Droit : tourner le plateau (clic : menu)   ·   Milieu ou Maj : décaler   ·   Molette : zoom   ·   F : ajuster à l'écran", "de": "Links auf Teil: verschieben   ·   Rechts: Platte drehen (Klick: Menü)   ·   Mitte oder Umschalt: verschieben   ·   Rad: Zoom   ·   F: einpassen", "it": "Sinistro sul pezzo: sposta   ·   Destro: ruota il piatto (clic: menu)   ·   Centrale o Maiusc: trascina vista   ·   Rotella: zoom   ·   F: adatta", "ja": "パーツを左ドラッグ：移動   ·   右ドラッグ：プレート回転（クリック：メニュー）   ·   中ボタン/Shift：パン   ·   ホイール：ズーム   ·   F：全体表示"},
    "Esquerdo na peça": {"en": "Left on a part", "es": "Izquierdo en la pieza", "fr": "Gauche sur une pièce", "de": "Links auf ein Teil", "it": "Sinistro sul pezzo", "ja": "パーツ上で左ボタン"},
    "Arrastar: mover a peça": {"en": "Drag: move the part", "es": "Arrastrar: mover la pieza", "fr": "Glisser : déplacer la pièce", "de": "Ziehen: Teil verschieben", "it": "Trascina: sposta il pezzo", "ja": "ドラッグ：パーツを移動"},
    "Arrastar: girar a mesa · clique: menu": {"en": "Drag: rotate the plate · click: menu", "es": "Arrastrar: girar la cama · clic: menú", "fr": "Glisser : tourner le plateau · clic : menu", "de": "Ziehen: Platte drehen · Klick: Menü", "it": "Trascina: ruota il piatto · clic: menu", "ja": "ドラッグ：プレート回転 · クリック：メニュー"},
    "Botão do meio · Shift + arrastar": {"en": "Middle button · Shift + drag", "es": "Botón central · Shift + arrastrar", "fr": "Bouton du milieu · Maj + glisser", "de": "Mittlere Taste · Umschalt + Ziehen", "it": "Tasto centrale · Maiusc + trascina", "ja": "中ボタン · Shift + ドラッグ"},
    "Deslocar a vista": {"en": "Pan the view", "es": "Desplazar la vista", "fr": "Décaler la vue", "de": "Ansicht verschieben", "it": "Sposta la vista", "ja": "視点を移動"},
    "parado": {"en": "idle", "es": "en reposo", "fr": "au repos", "de": "ruht", "it": "fermo", "ja": "停止中"},
    "{n} triângulos": {"en": "{n} triangles", "es": "{n} triángulos", "fr": "{n} triangles", "de": "{n} Dreiecke", "it": "{n} triangoli", "ja": "三角形 {n}"},
    "Girar sozinho (clique na mesa para parar)": {"en": "Auto-rotate (click the plate to stop)", "es": "Girar solo (clic en la cama para parar)", "fr": "Rotation automatique (cliquez sur le plateau pour arrêter)", "de": "Automatisch drehen (Klick auf die Platte stoppt)", "it": "Rotazione automatica (clic sul piatto per fermare)", "ja": "自動回転（プレートをクリックで停止）"},
    "Mesa do MeshDeck": {"en": "MeshDeck plate", "es": "Cama de MeshDeck", "fr": "Plateau MeshDeck", "de": "MeshDeck-Platte", "it": "Piatto MeshDeck", "ja": "MeshDeck プレート"},
    "Este arquivo de mesa está corrompido ou não é do MeshDeck.": {"en": "This plate file is damaged or is not from MeshDeck.", "es": "Este archivo de cama está dañado o no es de MeshDeck.", "fr": "Ce fichier de plateau est endommagé ou ne vient pas de MeshDeck.", "de": "Diese Plattendatei ist beschädigt oder stammt nicht von MeshDeck.", "it": "Questo file del piatto è danneggiato o non è di MeshDeck.", "ja": "このプレートファイルは壊れているか、MeshDeck のものではありません。"},
    "Esta mesa está vazia.": {"en": "This plate is empty.", "es": "Esta cama está vacía.", "fr": "Ce plateau est vide.", "de": "Diese Platte ist leer.", "it": "Questo piatto è vuoto.", "ja": "このプレートは空です。"},
    "Arraste para girar  ·  Roda: zoom  ·  Dois cliques: abrir": {"en": "Drag to rotate  ·  Wheel: zoom  ·  Double-click: open", "es": "Arrastra para girar  ·  Rueda: zoom  ·  Doble clic: abrir", "fr": "Glisser pour tourner  ·  Molette : zoom  ·  Double-clic : ouvrir", "de": "Ziehen: drehen  ·  Rad: Zoom  ·  Doppelklick: öffnen", "it": "Trascina per ruotare  ·  Rotella: zoom  ·  Doppio clic: apri", "ja": "ドラッグ：回転  ·  ホイール：ズーム  ·  ダブルクリック：開く"},
    "{a} de {b}": {"en": "{a} of {b}", "es": "{a} de {b}", "fr": "{a} sur {b}", "de": "{a} von {b}", "it": "{a} di {b}", "ja": "{b} 件中 {a} 件目"},
    "faltou memória para abrir este modelo": {"en": "not enough memory to open this model", "es": "no hay memoria suficiente para abrir este modelo", "fr": "mémoire insuffisante pour ouvrir ce modèle", "de": "nicht genug Speicher für dieses Modell", "it": "memoria insufficiente per aprire questo modello", "ja": "メモリ不足のためこのモデルを開けません"},
    "Salvar mesa": {"en": "Save plate", "es": "Guardar cama", "fr": "Enregistrer le plateau", "de": "Platte speichern", "it": "Salva piatto", "ja": "プレートを保存"},
    "Guardar a mesa com todas as peças no lugar, para continuar depois (Ctrl+S)": {"en": "Save the plate with every part in place, to continue later (Ctrl+S)", "es": "Guardar la cama con todas las piezas en su lugar, para continuar después (Ctrl+S)", "fr": "Enregistrer le plateau avec toutes les pièces en place, pour continuer plus tard (Ctrl+S)", "de": "Platte mit allen Teilen an ihrem Platz speichern und später weitermachen (Strg+S)", "it": "Salva il piatto con tutti i pezzi al loro posto, per continuare dopo (Ctrl+S)", "ja": "全パーツの配置ごとプレートを保存し、後で続ける (Ctrl+S)"},
    "Salvar": {"en": "Save", "es": "Guardar", "fr": "Enregistrer", "de": "Speichern", "it": "Salva", "ja": "保存"},
    "Salvar como…": {"en": "Save as…", "es": "Guardar como…", "fr": "Enregistrer sous…", "de": "Speichern unter…", "it": "Salva con nome…", "ja": "名前を付けて保存…"},
    "Minha mesa": {"en": "My plate", "es": "Mi cama", "fr": "Mon plateau", "de": "Meine Platte", "it": "Il mio piatto", "ja": "マイプレート"},
    "Salvando a mesa…": {"en": "Saving the plate…", "es": "Guardando la cama…", "fr": "Enregistrement du plateau…", "de": "Platte wird gespeichert…", "it": "Salvataggio del piatto…", "ja": "プレートを保存しています…"},
    "Não foi possível salvar a mesa:": {"en": "Could not save the plate:", "es": "No se pudo guardar la cama:", "fr": "Impossible d'enregistrer le plateau :", "de": "Platte konnte nicht gespeichert werden:", "it": "Impossibile salvare il piatto:", "ja": "プレートを保存できませんでした："},
    "Mesa salva: {c}": {"en": "Plate saved: {c}", "es": "Cama guardada: {c}", "fr": "Plateau enregistré : {c}", "de": "Platte gespeichert: {c}", "it": "Piatto salvato: {c}", "ja": "プレートを保存しました：{c}"},
    "Tema do programa": {"en": "Program theme", "es": "Tema del programa", "fr": "Thème du programme", "de": "Programmdesign", "it": "Tema del programma", "ja": "プログラムのテーマ"},
    "Seguir o Windows": {"en": "Follow Windows", "es": "Seguir a Windows", "fr": "Suivre Windows", "de": "Wie Windows", "it": "Segui Windows", "ja": "Windows に合わせる"},
    "Escuro": {"en": "Dark", "es": "Oscuro", "fr": "Sombre", "de": "Dunkel", "it": "Scuro", "ja": "ダーク"},
    "Claro": {"en": "Light", "es": "Claro", "fr": "Clair", "de": "Hell", "it": "Chiaro", "ja": "ライト"},
    "Mostrar triângulos e FPS": {"en": "Show triangles and FPS", "es": "Mostrar triángulos y FPS", "fr": "Afficher les triangles et les FPS", "de": "Dreiecke und FPS anzeigen", "it": "Mostra triangoli e FPS", "ja": "三角形数と FPS を表示"},
    "Prévia girando na Biblioteca": {"en": "Rotating preview in the Library", "es": "Vista previa giratoria en la Biblioteca", "fr": "Aperçu rotatif dans la Bibliothèque", "de": "Rotierende Vorschau in der Bibliothek", "it": "Anteprima rotante nella Libreria", "ja": "ライブラリで回転プレビュー"},
    "Clique de novo para esconder o painel": {"en": "Click again to hide the panel", "es": "Haz clic de nuevo para ocultar el panel", "fr": "Cliquez à nouveau pour masquer le panneau", "de": "Erneut klicken, um den Bereich auszublenden", "it": "Clicca di nuovo per nascondere il pannello", "ja": "もう一度クリックするとパネルを隠します"},
    "Programa": {"en": "Program", "es": "Programa", "fr": "Programme", "de": "Programm", "it": "Programma", "ja": "プログラム"},
}
