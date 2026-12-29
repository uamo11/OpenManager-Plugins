#!/usr/bin/env python3
"""Writes the manifest.json of the plugins whose program is a script of this folder.

    python3 programs/build.py            # then scripts/build_registry.py

A plugin has one file, so its manifest carries the script that installs it, with the program inside.
Written by hand that would be one line of thousands of characters: here each program is a .sh file,
and the texts of a plugin are together in its seven languages.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
PLUGINS = HERE.parent / "plugins"
LANGUAGES = ("en", "es", "zh-CN", "ru", "pt-BR", "id", "vi")
# How the phone names them in $LANGUAGE.
PATTERNS = {"es": "es", "zh-CN": "zh", "ru": "ru", "pt-BR": "pt", "id": "in|id", "vi": "vi"}
SHOTS = "https://raw.githubusercontent.com/uamo11/OpenManager-Plugins/main/plugins/{slug}/screenshots/{name}"

MESSAGES = {
    "SAVED": ("Saved", "Guardado", "已保存", "Сохранено", "Salvo", "Disimpan", "Đã lưu"),
    "FAILED": ("It could not be done", "No se pudo hacer", "操作失败", "Не удалось выполнить", "Não foi possível fazer", "Tidak dapat dilakukan", "Không thực hiện được"),
    "CONVERTING": ("Converting:", "Convirtiendo:", "正在转换：", "Преобразование:", "Convertendo:", "Mengonversi:", "Đang chuyển đổi:"),
    "READING": ("Reading…", "Leyendo…", "正在读取…", "Чтение…", "Lendo…", "Membaca…", "Đang đọc…"),
    "PAGE": ("Page", "Página", "页", "Страница", "Página", "Halaman", "Trang"),
    "EMPTY": ("No text was found", "No se encontró texto", "未找到文字", "Текст не найден", "Nenhum texto encontrado", "Teks tidak ditemukan", "Không tìm thấy văn bản"),
    "OFFICE": (
        "Presentations need LibreOffice: choose it in Settings → Plugins → Document Converter → Engine",
        "Las presentaciones necesitan LibreOffice: elígelo en Ajustes → Plugins → Document Converter → Motor",
        "演示文稿需要 LibreOffice：请在 设置 → 插件 → Document Converter → 引擎 中选择",
        "Для презентаций нужен LibreOffice: выберите его в Настройки → Плагины → Document Converter → Движок",
        "Apresentações precisam do LibreOffice: escolha-o em Configurações → Plugins → Document Converter → Motor",
        "Presentasi memerlukan LibreOffice: pilih di Setelan → Plugin → Document Converter → Mesin",
        "Bản trình bày cần LibreOffice: chọn trong Cài đặt → Plugin → Document Converter → Bộ máy"),
    "NO_VIDEO": ("This file has no video", "Este archivo no tiene vídeo", "此文件没有视频", "В этом файле нет видео", "Este arquivo não tem vídeo", "File ini tidak memiliki video", "Tệp này không có video"),
    "SMALLER": ("smaller", "reducido", "压缩", "сжато", "reduzido", "kecil", "nén"),
    "CUT": ("cut", "corte", "剪辑", "фрагмент", "corte", "potongan", "cắt"),
    "TIMES": ("It could not be cut. Write the times like 1:30 or 0:01:30.5", "No se pudo cortar. Escribe los tiempos como 1:30 o 0:01:30.5",
              "无法剪辑。时间格式如 1:30 或 0:01:30.5", "Не удалось вырезать. Время пишется так: 1:30 или 0:01:30.5",
              "Não foi possível cortar. Escreva os tempos como 1:30 ou 0:01:30.5", "Tidak dapat dipotong. Tulis waktu seperti 1:30 atau 0:01:30.5",
              "Không cắt được. Viết thời gian như 1:30 hoặc 0:01:30.5"),
    "UPDATING": ("Looking for a new version of yt-dlp…", "Buscando una versión nueva de yt-dlp…", "正在检查 yt-dlp 新版本…", "Поиск новой версии yt-dlp…",
                 "Procurando uma versão nova do yt-dlp…", "Mencari versi baru yt-dlp…", "Đang tìm phiên bản mới của yt-dlp…"),
    "LOOKING": ("Looking for the code of the game…", "Buscando el código del juego…", "正在查找游戏代码…", "Поиск кода игры…",
                "Procurando o código do jogo…", "Mencari kode gim…", "Đang tìm mã của trò chơi…"),
    "MONO": ("This game uses Mono, not Il2Cpp: its classes are the .dll files of assets/bin/Data/Managed",
             "Este juego usa Mono, no Il2Cpp: sus clases son los .dll de assets/bin/Data/Managed",
             "此游戏使用 Mono 而非 Il2Cpp：其类位于 assets/bin/Data/Managed 的 .dll 文件中",
             "Эта игра использует Mono, а не Il2Cpp: её классы — файлы .dll в assets/bin/Data/Managed",
             "Este jogo usa Mono, não Il2Cpp: suas classes são os .dll de assets/bin/Data/Managed",
             "Gim ini memakai Mono, bukan Il2Cpp: kelasnya adalah file .dll di assets/bin/Data/Managed",
             "Trò chơi này dùng Mono, không phải Il2Cpp: các lớp là tệp .dll trong assets/bin/Data/Managed"),
    "PARTS": ("Part of the game is missing. If it was split in several APKs, choose the .apks or .xapk with all of them",
              "Falta una parte del juego. Si estaba dividido en varios APK, elige el .apks o .xapk con todos",
              "缺少游戏的一部分。如果它被拆分为多个 APK，请选择包含全部的 .apks 或 .xapk",
              "Не хватает части игры. Если она разделена на несколько APK, выберите .apks или .xapk со всеми",
              "Falta uma parte do jogo. Se ele estava dividido em vários APKs, escolha o .apks ou .xapk com todos",
              "Sebagian gim tidak ada. Jika terbagi dalam beberapa APK, pilih .apks atau .xapk yang memuat semuanya",
              "Thiếu một phần của trò chơi. Nếu được chia thành nhiều APK, hãy chọn tệp .apks hoặc .xapk chứa tất cả"),
    "NO_UNITY": ("This app is not made with Unity", "Esta app no está hecha con Unity", "此应用不是用 Unity 制作的", "Это приложение сделано не на Unity",
                 "Este app não foi feito com Unity", "Aplikasi ini tidak dibuat dengan Unity", "Ứng dụng này không được làm bằng Unity"),
    "UNSUPPORTED": ("This game could not be read: its files are encrypted or changed, or its version of Unity is not supported yet",
                    "No se pudo leer este juego: tiene los archivos cifrados o cambiados, o su versión de Unity no es compatible todavía",
                    "无法读取此游戏：其文件已加密或被修改，或尚不支持其 Unity 版本",
                    "Не удалось прочитать эту игру: её файлы зашифрованы или изменены, либо её версия Unity пока не поддерживается",
                    "Não foi possível ler este jogo: os arquivos estão criptografados ou alterados, ou a versão do Unity ainda não é compatível",
                    "Gim ini tidak dapat dibaca: filenya terenkripsi atau diubah, atau versi Unity-nya belum didukung",
                    "Không đọc được trò chơi này: tệp đã bị mã hóa hoặc thay đổi, hoặc phiên bản Unity chưa được hỗ trợ"),
    "PAIR": ("Both libil2cpp.so and global-metadata.dat are needed: put them in the same folder or choose the other one",
             "Hacen falta libil2cpp.so y global-metadata.dat: ponlos en la misma carpeta o elige el otro",
             "需要 libil2cpp.so 和 global-metadata.dat：请放在同一文件夹中，或选择另一个文件",
             "Нужны и libil2cpp.so, и global-metadata.dat: положите их в одну папку или выберите второй",
             "São necessários libil2cpp.so e global-metadata.dat: coloque-os na mesma pasta ou escolha o outro",
             "Diperlukan libil2cpp.so dan global-metadata.dat: letakkan di folder yang sama atau pilih yang lain",
             "Cần cả libil2cpp.so và global-metadata.dat: đặt chúng trong cùng thư mục hoặc chọn tệp còn lại"),
    "CHOOSE": ("Choose the game: its .apk, or its libil2cpp.so and global-metadata.dat", "Elige el juego: su .apk, o su libil2cpp.so y global-metadata.dat",
               "请选择游戏：其 .apk，或其 libil2cpp.so 和 global-metadata.dat", "Выберите игру: её .apk или её libil2cpp.so и global-metadata.dat",
               "Escolha o jogo: o .apk, ou o libil2cpp.so e o global-metadata.dat", "Pilih gim: .apk-nya, atau libil2cpp.so dan global-metadata.dat-nya",
               "Hãy chọn trò chơi: tệp .apk, hoặc libil2cpp.so và global-metadata.dat"),
    "NO_MATCH": ("No class of the game matches the filter:", "Ninguna clase del juego coincide con el filtro:", "游戏中没有与筛选条件匹配的类：", "Ни один класс игры не подходит под фильтр:",
                 "Nenhuma classe do jogo corresponde ao filtro:", "Tidak ada kelas gim yang cocok dengan filter:", "Không có lớp nào của trò chơi khớp với bộ lọc:"),
    "ANALYSING": ("Analysing the code…", "Analizando el código…", "正在分析代码…", "Анализ кода…", "Analisando o código…", "Menganalisis kode…", "Đang phân tích mã…"),
    "WHICH": ("Write the name or the address of a function: the report has the list", "Escribe el nombre o la dirección de una función: la lista está en el informe",
              "请输入函数的名称或地址：列表在报告中", "Введите имя или адрес функции: список есть в отчёте",
              "Escreva o nome ou o endereço de uma função: a lista está no relatório", "Tulis nama atau alamat fungsi: daftarnya ada di laporan",
              "Hãy nhập tên hoặc địa chỉ của hàm: danh sách có trong báo cáo"),
}

OWN_LANGUAGE = """case $LANGUAGE in
    zh_TW*|zh_HK*) own=chi_tra ;; zh*) own=chi_sim ;; es*) own=spa ;; ru*) own=rus ;; pt*) own=por ;; in*|id*) own=ind ;; vi*) own=vie ;;
    fr*) own=fra ;; de*) own=deu ;; it*) own=ita ;; ja*) own=jpn ;; ko*) own=kor ;; ar*) own=ara ;; hi*) own=hin ;; tr*) own=tur ;;
    pl*) own=pol ;; uk*) own=ukr ;; nl*) own=nld ;; th*) own=tha ;; ro*) own=ron ;; cs*) own=ces ;; *) own= ;;
esac"""


def program(name, script):
    """The lines that write it, with the messages that it uses in every language."""
    source = (HERE / script).read_text(encoding="utf-8").rstrip()
    common = (HERE / "common.sh").read_text(encoding="utf-8").rstrip()
    used = [key for key in MESSAGES if "$" + key in source + common or "${1:-$" + key in common]
    def texts(index):
        return " ".join(f"{key}='{MESSAGES[key][index]}'" for key in used)
    assert not any("'" in text for key in used for text in MESSAGES[key])
    lines = ["#!/bin/sh", "case ${LANGUAGE%%_*} in"]
    lines += [f"{PATTERNS[language]}) {texts(LANGUAGES.index(language))} ;;" for language in LANGUAGES[1:]]
    lines += [f"*) {texts(0)} ;;", "esac", common, source]
    return f"mkdir -p /root/.local/bin\ncat > /root/.local/bin/{name} <<'OM_END'\n" + "\n".join(lines) + f"\nOM_END\nchmod 755 /root/.local/bin/{name}"


def t(*texts):
    assert len(texts) == len(LANGUAGES), texts
    return dict(zip(LANGUAGES, texts))


def same(text):
    return t(*[text] * len(LANGUAGES))


class Texts:
    def __init__(self):
        self.of = {language: {} for language in LANGUAGES}

    def add(self, key, texts):
        for language in LANGUAGES:
            # The manifest has the English texts in their place, except those of the options.
            if language != "en" or key.startswith("option."):
                self.of[language][key] = texts[language]
        return texts["en"]


def setting(texts, key, title, kind, default="", options=None, description=None, **more):
    result = {"key": key, "title": texts.add(f"setting.{key}", title), "type": kind, "defaultValue": default}
    if options:
        # Its value is what the command gets; the list shows its text.
        result["options"] = list(options)
        for value, text in options.items():
            if text:
                texts.add(f"option.{key}.{value}", text)
    if description:
        result["description"] = texts.add(f"setting.{key}.description", description)
    return {**result, **more}


def action(texts, key, title, command, extensions=None, inputs=(), icon="terminal"):
    result = {"id": key, "type": "file_action" if extensions else "folder_action", "title": texts.add(f"action.{key}", title), "icon": icon}
    if extensions:
        result["extensions"] = extensions.split()
        # A tap keeps opening the file.
        result["menuOnly"] = True
    if inputs:
        result["inputs"] = list(inputs)
    return {**result, "runner": {"kind": "terminal_command", "commandTemplate": command, "cwd": "{dir}"}}


def write(slug, name, version, category, credit, description, tool, texts=None, settings=(), actions=()):
    texts = texts or Texts()
    texts.of = {language: {"description": description[language], **found} if language != "en" else found for language, found in texts.of.items()}
    english = description["en"]
    # The ones that are not a program for the terminal.
    is_locked = tool.get("ui") in ("proxy_check", "voices")
    manifest = {
        "format": "omplugin", "schemaVersion": 1, "minVersionCode": 259, "id": f"org.openmanager.{slug}", "name": name, "version": version,
        "author": "uamo11", **({"credit": credit} if credit else {}), "category": category, "icon": "icon.png",
        "screenshots": [SHOTS.format(slug=slug, name=shot.name) for shot in sorted((PLUGINS / slug / "screenshots").glob("*.png"))],
        "description": english,
        "permissions": ["network.https"] if is_locked else ["terminal.exec"] + (["file.read"] if actions else []) + ["network.https"],
        "tool": {"runtime": tool.pop("runtime"), **({"ui": tool.pop("ui")} if "ui" in tool else {}), "abis": ["arm64-v8a", "x86_64"], **tool},
        "settings": list(settings), "actions": list(actions),
        "translations": {language: found for language, found in texts.of.items() if found},
    }
    if not manifest["screenshots"]:
        del manifest["screenshots"]
    if not manifest["settings"]:
        del manifest["settings"]
    folder = PLUGINS / slug
    folder.mkdir(exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{slug} {version}: install {len(tool.get('install', ''))} characters")


def lua(where):
    """Runs a script with the arguments of the settings or of the question, written as in a terminal."""
    return ("args={" + where + ".arguments}; eval \"set -- $args\"; set -- {path} \"$@\"; if [ {setting.warnings} = true ]; then set -- -W \"$@\"; fi; "
            "if [ {setting.console} = true ]; then set -- -i \"$@\"; fi; lua \"$@\"")


# --- OCR -----------------------------------------------------------------------------------------
x = Texts()
write(
    "ocr", "Text from Images (OCR)", "1.0.0", "Documents", None,
    t("Reads the text of photos, screenshots and scanned PDFs with Tesseract, on the phone: nothing is sent anywhere. Long press an image or a PDF to save its text in a .txt, or to make a PDF whose text can be searched and copied. It installs English and the language of the phone; more than 60 others can be added in its settings.",
      "Lee el texto de fotos, capturas y PDF escaneados con Tesseract, en el teléfono: no se envía nada. Mantén pulsada una imagen o un PDF para guardar su texto en un .txt, o para crear un PDF cuyo texto se pueda buscar y copiar. Instala inglés y el idioma del teléfono; en sus ajustes se pueden añadir más de 60.",
      "使用 Tesseract 在手机上读取照片、截图和扫描 PDF 中的文字，不会上传任何内容。长按图片或 PDF，可将文字保存为 .txt，或生成可搜索、可复制文字的 PDF。默认安装英语和手机语言，可在设置中添加 60 多种语言。",
      "Читает текст с фотографий, снимков экрана и отсканированных PDF с помощью Tesseract прямо на телефоне: ничего никуда не отправляется. Удерживайте изображение или PDF, чтобы сохранить текст в .txt или создать PDF с поиском и копированием текста. Устанавливаются английский и язык телефона; в настройках можно добавить более 60 других.",
      "Lê o texto de fotos, capturas e PDFs digitalizados com o Tesseract, no telefone: nada é enviado. Mantenha pressionada uma imagem ou um PDF para salvar o texto em um .txt ou criar um PDF com texto pesquisável e copiável. Instala inglês e o idioma do telefone; mais de 60 outros podem ser adicionados nas configurações.",
      "Membaca teks dari foto, tangkapan layar, dan PDF hasil pindai dengan Tesseract, di ponsel: tidak ada yang dikirim. Tekan lama gambar atau PDF untuk menyimpan teksnya ke .txt, atau membuat PDF yang teksnya dapat dicari dan disalin. Memasang bahasa Inggris dan bahasa ponsel; lebih dari 60 lainnya dapat ditambahkan di setelannya.",
      "Đọc chữ trong ảnh, ảnh chụp màn hình và PDF quét bằng Tesseract, ngay trên điện thoại: không gửi đi đâu cả. Nhấn giữ ảnh hoặc PDF để lưu chữ vào tệp .txt, hoặc tạo PDF có thể tìm kiếm và sao chép chữ. Cài sẵn tiếng Anh và ngôn ngữ của điện thoại; có thể thêm hơn 60 ngôn ngữ khác trong cài đặt."),
    {"runtime": "linux", "downloadMb": 41, "packages": ["tesseract-ocr", "tesseract-ocr-data-osd", "poppler-utils"],
     "install": OWN_LANGUAGE + """
languages=$(echo "$SETTING_LANGUAGES" | tr ',+' '  ' | xargs)
[ -n "$languages" ] || languages=$(echo eng $own)
for l in $languages; do
    case $l in *[!a-z_]*) echo "Not the code of a language: $l"; exit 1 ;; esac
    packages="$packages tesseract-ocr-data-$l"
done
apk add -q --no-progress -u -t "$EXTRA_GROUP" $packages
mkdir -p /root/.om-ocr
echo "$languages" | tr ' ' '+' > /root/.om-ocr/languages
""" + program("ocr", "ocr.sh"),
     "version": "tesseract --version | head -n 1", "files": ["/root/.om-ocr", "/root/.local/bin/ocr"],
     "commands": {"ocr": "/root/.local/bin/ocr", "tesseract": "/usr/bin/tesseract"}},
    x,
    [setting(x, "languages", t("Languages", "Idiomas", "语言", "Языки", "Idiomas", "Bahasa", "Ngôn ngữ"), "string",
             description=t("Codes separated by spaces: eng spa fra deu por rus chi_sim jpn kor ara… Empty: English and the language of the phone. Fewer languages read faster and better.",
                           "Códigos separados por espacios: eng spa fra deu por rus chi_sim jpn kor ara… Vacío: inglés y el idioma del teléfono. Con menos idiomas lee más rápido y mejor.",
                           "用空格分隔的代码：eng spa fra deu por rus chi_sim jpn kor ara…留空：英语和手机语言。语言越少，读取越快越准。",
                           "Коды через пробел: eng spa fra deu por rus chi_sim jpn kor ara… Пусто: английский и язык телефона. Чем меньше языков, тем быстрее и точнее.",
                           "Códigos separados por espaços: eng spa fra deu por rus chi_sim jpn kor ara… Vazio: inglês e o idioma do telefone. Com menos idiomas, lê mais rápido e melhor.",
                           "Kode dipisah spasi: eng spa fra deu por rus chi_sim jpn kor ara… Kosong: Inggris dan bahasa ponsel. Makin sedikit bahasa, makin cepat dan baik.",
                           "Mã cách nhau bằng dấu cách: eng spa fra deu por rus chi_sim jpn kor ara… Để trống: tiếng Anh và ngôn ngữ điện thoại. Càng ít ngôn ngữ càng nhanh và chính xác."),
             reinstall=True)],
    [action(x, "text", t("Extract the text", "Extraer el texto", "提取文字", "Извлечь текст", "Extrair o texto", "Ekstrak teks", "Trích xuất chữ"),
            "ocr text {path}", "jpg jpeg png webp bmp tif tiff pdf"),
     action(x, "pdf", t("Make a searchable PDF", "Crear un PDF con texto", "生成可搜索的 PDF", "Создать PDF с текстом", "Criar um PDF pesquisável", "Buat PDF yang dapat dicari", "Tạo PDF tìm kiếm được"),
            "ocr pdf {path}", "jpg jpeg png webp bmp tif tiff pdf")])

# --- Documents -----------------------------------------------------------------------------------
x = Texts()
FORMAT = t("Convert to", "Convertir a", "转换为", "Преобразовать в", "Converter para", "Konversi ke", "Chuyển sang")
def formats(names):
    texts = {"html": t("Web page (HTML)", "Página web (HTML)", "网页 (HTML)", "Веб-страница (HTML)", "Página web (HTML)", "Halaman web (HTML)", "Trang web (HTML)"),
             "txt": t("Text (TXT)", "Texto (TXT)", "文本 (TXT)", "Текст (TXT)", "Texto (TXT)", "Teks (TXT)", "Văn bản (TXT)"),
             "pdf": same("PDF"), "docx": same("Word (DOCX)"), "odt": same("LibreOffice (ODT)"), "rtf": same("RTF"),
             "xlsx": same("Excel (XLSX)"), "ods": same("LibreOffice (ODS)"), "csv": same("CSV")}
    return {name: texts[name] for name in names.split()}
write(
    "documents", "Document Converter", "1.0.0", "Documents", None,
    t("Converts documents on the phone, without sending them anywhere: old and new Word files (.doc, .docx), ODT and RTF to PDF, DOCX, ODT, web page or text; Excel sheets (.xls, .xlsx) and ODS to PDF, XLSX, ODS or CSV. Long press the file to choose. The light engine is AbiWord and Gnumeric; LibreOffice, optional and much bigger, keeps complex designs better and also does PowerPoint.",
      "Convierte documentos en el teléfono, sin enviarlos a ningún sitio: Word antiguo y nuevo (.doc, .docx), ODT y RTF a PDF, DOCX, ODT, página web o texto; hojas de Excel (.xls, .xlsx) y ODS a PDF, XLSX, ODS o CSV. Mantén pulsado el archivo para elegir. El motor ligero es AbiWord y Gnumeric; LibreOffice, opcional y mucho más grande, respeta mejor los diseños complejos y también hace PowerPoint.",
      "在手机上转换文档，不会上传：新旧 Word 文件（.doc、.docx）、ODT 和 RTF 可转为 PDF、DOCX、ODT、网页或文本；Excel 表格（.xls、.xlsx）和 ODS 可转为 PDF、XLSX、ODS 或 CSV。长按文件即可选择。轻量引擎为 AbiWord 和 Gnumeric；可选的 LibreOffice 体积大得多，但能更好地保留复杂排版，并支持 PowerPoint。",
      "Преобразует документы на телефоне, никуда их не отправляя: старые и новые файлы Word (.doc, .docx), ODT и RTF — в PDF, DOCX, ODT, веб-страницу или текст; таблицы Excel (.xls, .xlsx) и ODS — в PDF, XLSX, ODS или CSV. Удерживайте файл, чтобы выбрать. Лёгкий движок — AbiWord и Gnumeric; LibreOffice, необязательный и гораздо больший, лучше сохраняет сложное оформление и работает с PowerPoint.",
      "Converte documentos no telefone, sem enviá-los a lugar nenhum: Word antigo e novo (.doc, .docx), ODT e RTF para PDF, DOCX, ODT, página web ou texto; planilhas do Excel (.xls, .xlsx) e ODS para PDF, XLSX, ODS ou CSV. Mantenha o arquivo pressionado para escolher. O motor leve é AbiWord e Gnumeric; o LibreOffice, opcional e bem maior, preserva melhor layouts complexos e também faz PowerPoint.",
      "Mengonversi dokumen di ponsel tanpa mengirimnya ke mana pun: Word lama dan baru (.doc, .docx), ODT dan RTF ke PDF, DOCX, ODT, halaman web, atau teks; lembar Excel (.xls, .xlsx) dan ODS ke PDF, XLSX, ODS, atau CSV. Tekan lama file untuk memilih. Mesin ringannya AbiWord dan Gnumeric; LibreOffice, opsional dan jauh lebih besar, lebih menjaga tata letak rumit dan juga mendukung PowerPoint.",
      "Chuyển đổi tài liệu ngay trên điện thoại, không gửi đi đâu: Word cũ và mới (.doc, .docx), ODT và RTF sang PDF, DOCX, ODT, trang web hoặc văn bản; bảng tính Excel (.xls, .xlsx) và ODS sang PDF, XLSX, ODS hoặc CSV. Nhấn giữ tệp để chọn. Bộ máy nhẹ là AbiWord và Gnumeric; LibreOffice, tùy chọn và lớn hơn nhiều, giữ bố cục phức tạp tốt hơn và hỗ trợ cả PowerPoint."),
    {"runtime": "linux", "downloadMb": 48,
     "packages": ["abiword", "abiword-plugin-openxml", "abiword-plugin-pdf", "gnumeric", "catdoc", "font-liberation", "font-carlito"],
     "install": """if [ "$SETTING_ENGINE" = libreoffice ]; then
    apk add -q --no-progress -u -t "$EXTRA_GROUP" libreoffice-writer libreoffice-calc libreoffice-impress
else
    apk del -q --no-progress "$EXTRA_GROUP" 2> /dev/null || true
    rm -rf /root/.om-documents
fi
mkdir -p /root/.om-documents /etc/fonts/conf.d
# The fonts of the phone, for the alphabets that the others do not have.
echo '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>/system/fonts</dir></fontconfig>' > /etc/fonts/conf.d/90-phone.conf
""" + program("document", "documents.sh"),
     "version": "document --version", "files": ["/root/.om-documents", "/root/.local/bin/document"],
     "commands": {"document": "/root/.local/bin/document"}},
    x,
    [setting(x, "engine", t("Engine", "Motor", "引擎", "Движок", "Motor", "Mesin", "Bộ máy"), "select", "light",
             {"light": t("Light: AbiWord and Gnumeric", "Ligero: AbiWord y Gnumeric", "轻量：AbiWord 和 Gnumeric", "Лёгкий: AbiWord и Gnumeric", "Leve: AbiWord e Gnumeric", "Ringan: AbiWord dan Gnumeric", "Nhẹ: AbiWord và Gnumeric"),
              "libreoffice": t("LibreOffice (about 390 MB more)", "LibreOffice (unos 390 MB más)", "LibreOffice（另需约 390 MB）", "LibreOffice (ещё около 390 МБ)", "LibreOffice (cerca de 390 MB a mais)", "LibreOffice (sekitar 390 MB lagi)", "LibreOffice (thêm khoảng 390 MB)")},
             t("LibreOffice downloads about 390 MB and takes up 1 GB. It keeps complex documents better and is needed for presentations.",
               "LibreOffice descarga unos 390 MB y ocupa 1 GB. Respeta mejor los documentos complejos y hace falta para las presentaciones.",
               "LibreOffice 需下载约 390 MB，占用 1 GB。它能更好地保留复杂文档，演示文稿必须使用它。",
               "LibreOffice загружает около 390 МБ и занимает 1 ГБ. Он лучше сохраняет сложные документы и нужен для презентаций.",
               "O LibreOffice baixa cerca de 390 MB e ocupa 1 GB. Preserva melhor documentos complexos e é necessário para apresentações.",
               "LibreOffice mengunduh sekitar 390 MB dan memakai 1 GB. Lebih menjaga dokumen rumit dan diperlukan untuk presentasi.",
               "LibreOffice tải khoảng 390 MB và chiếm 1 GB. Giữ tài liệu phức tạp tốt hơn và cần cho bản trình bày."),
             reinstall=True)],
    [action(x, "document", t("Convert the document", "Convertir el documento", "转换文档", "Преобразовать документ", "Converter o documento", "Konversi dokumen", "Chuyển đổi tài liệu"),
            "document {input.format} {path}", "doc dot docx dotx odt rtf abw", [setting(x, "format", FORMAT, "select", "pdf", formats("pdf docx odt rtf html txt"))]),
     action(x, "sheet", t("Convert the spreadsheet", "Convertir la hoja de cálculo", "转换表格", "Преобразовать таблицу", "Converter a planilha", "Konversi lembar kerja", "Chuyển đổi bảng tính"),
            "document {input.format} {path}", "xls xlsx xlsm ods csv", [setting(x, "format", FORMAT, "select", "pdf", formats("pdf xlsx ods csv html"))]),
     action(x, "slides", t("Convert the presentation", "Convertir la presentación", "转换演示文稿", "Преобразовать презентацию", "Converter a apresentação", "Konversi presentasi", "Chuyển đổi bản trình bày"),
            "document {input.format} {path}", "ppt pps pptx ppsx odp", [setting(x, "format", FORMAT, "select", "pdf", formats("pdf txt"))])])

# --- FFmpeg --------------------------------------------------------------------------------------
x = Texts()
VIDEO = "mp4 mkv webm mov avi 3gp flv ts m4v mpg mpeg wmv ogv"
AUDIO = "mp3 m4a aac ogg opus oga flac wav wma amr"
def sound(name):
    return t(f"Sound: {name}", f"Sonido: {name}", f"音频：{name}", f"Звук: {name}", f"Som: {name}", f"Audio: {name}", f"Âm thanh: {name}")
def video(name):
    return t(f"Video: {name}", f"Vídeo: {name}", f"视频：{name}", f"Видео: {name}", f"Vídeo: {name}", f"Video: {name}", f"Video: {name}")
write(
    "ffmpeg", "FFmpeg · Video and Sound", "1.0.0", "Media", None,
    t("Converts, compresses and cuts videos and sound on the phone, with FFmpeg. Long press the file: change it to MP4, MKV, WebM, GIF, MP3, M4A, OGG, FLAC or WAV (also to take the sound out of a video), make it smaller to share it, or keep only a part, without losing quality. The original is never touched. The ffmpeg and ffprobe commands stay in the terminal too.",
      "Convierte, comprime y corta vídeos y sonido en el teléfono, con FFmpeg. Mantén pulsado el archivo: pásalo a MP4, MKV, WebM, GIF, MP3, M4A, OGG, FLAC o WAV (también para sacar el sonido de un vídeo), hazlo más pequeño para compartirlo o quédate solo con una parte, sin perder calidad. El original nunca se toca. Los comandos ffmpeg y ffprobe quedan también en la terminal.",
      "使用 FFmpeg 在手机上转换、压缩和剪辑视频与音频。长按文件：转为 MP4、MKV、WebM、GIF、MP3、M4A、OGG、FLAC 或 WAV（也可从视频中提取声音），压缩以便分享，或无损保留其中一段。绝不改动原文件。终端中也可使用 ffmpeg 和 ffprobe 命令。",
      "Преобразует, сжимает и обрезает видео и звук на телефоне с помощью FFmpeg. Удерживайте файл: переведите его в MP4, MKV, WebM, GIF, MP3, M4A, OGG, FLAC или WAV (в том числе чтобы извлечь звук из видео), уменьшите для отправки или оставьте только часть без потери качества. Оригинал никогда не меняется. Команды ffmpeg и ffprobe доступны и в терминале.",
      "Converte, comprime e corta vídeos e som no telefone, com o FFmpeg. Mantenha o arquivo pressionado: passe-o para MP4, MKV, WebM, GIF, MP3, M4A, OGG, FLAC ou WAV (também para tirar o som de um vídeo), deixe-o menor para compartilhar ou fique só com uma parte, sem perder qualidade. O original nunca é alterado. Os comandos ffmpeg e ffprobe também ficam no terminal.",
      "Mengonversi, mengompres, dan memotong video serta audio di ponsel dengan FFmpeg. Tekan lama file: ubah ke MP4, MKV, WebM, GIF, MP3, M4A, OGG, FLAC, atau WAV (juga untuk mengambil suara dari video), perkecil agar mudah dibagikan, atau simpan sebagian saja tanpa menurunkan kualitas. File asli tidak pernah diubah. Perintah ffmpeg dan ffprobe juga tersedia di terminal.",
      "Chuyển đổi, nén và cắt video, âm thanh ngay trên điện thoại bằng FFmpeg. Nhấn giữ tệp: chuyển sang MP4, MKV, WebM, GIF, MP3, M4A, OGG, FLAC hoặc WAV (cũng để tách âm thanh khỏi video), thu nhỏ để chia sẻ, hoặc chỉ giữ một đoạn mà không giảm chất lượng. Không bao giờ sửa tệp gốc. Lệnh ffmpeg và ffprobe cũng có trong terminal."),
    {"runtime": "linux", "downloadMb": 54, "packages": ["ffmpeg"], "install": program("mediatool", "ffmpeg.sh"),
     "version": "ffmpeg -version | head -n 1", "files": ["/root/.local/bin/mediatool"],
     "commands": {"mediatool": "/root/.local/bin/mediatool", "ffmpeg": "/usr/bin/ffmpeg", "ffprobe": "/usr/bin/ffprobe"}},
    x, (),
    [action(x, "convert", t("Convert", "Convertir", "转换", "Преобразовать", "Converter", "Konversi", "Chuyển đổi"),
            "mediatool convert {path} {input.format}", f"{VIDEO} {AUDIO} gif",
            [setting(x, "format", FORMAT, "select", "mp4", {"mp4": video("MP4"), "mkv": video("MKV"), "webm": video("WebM"), "gif": same("GIF"), "mp3": sound("MP3"),
                                                            "m4a": sound("M4A"), "ogg": sound("OGG"), "flac": sound("FLAC"), "wav": sound("WAV")})]),
     action(x, "compress", t("Make it smaller", "Hacerlo más pequeño", "压缩", "Уменьшить размер", "Deixar menor", "Perkecil ukuran", "Thu nhỏ"),
            "mediatool compress {path} {input.quality} {input.size}", VIDEO,
            [setting(x, "quality", t("Quality", "Calidad", "质量", "Качество", "Qualidade", "Kualitas", "Chất lượng"), "select", "medium",
                     {"high": t("High", "Alta", "高", "Высокое", "Alta", "Tinggi", "Cao"), "medium": t("Medium", "Media", "中", "Среднее", "Média", "Sedang", "Trung bình"),
                      "low": t("Low: the smallest file", "Baja: el archivo más pequeño", "低：文件最小", "Низкое: самый маленький файл", "Baixa: o menor arquivo", "Rendah: file terkecil", "Thấp: tệp nhỏ nhất")}),
             setting(x, "size", t("Resolution", "Resolución", "分辨率", "Разрешение", "Resolução", "Resolusi", "Độ phân giải"), "select", "original",
                     {"original": t("The same", "La misma", "保持不变", "Без изменений", "A mesma", "Tetap", "Giữ nguyên"), "1080": same("1080p"), "720": same("720p"), "480": same("480p")})]),
     action(x, "cut", t("Keep only a part", "Quedarse con una parte", "截取片段", "Оставить только часть", "Ficar só com uma parte", "Ambil sebagian saja", "Chỉ giữ một đoạn"),
            "mediatool cut {path} {input.start} {input.end} {input.exact}", f"{VIDEO} {AUDIO}",
            [setting(x, "start", t("From", "Desde", "开始", "С", "De", "Dari", "Từ"), "string", "0:00"),
             setting(x, "end", t("To (empty: the end)", "Hasta (vacío: el final)", "结束（留空：到结尾）", "До (пусто: до конца)", "Até (vazio: o fim)", "Sampai (kosong: akhir)", "Đến (để trống: hết)"), "string", ""),
             setting(x, "exact", t("Exact start (slower, it is encoded again)", "Inicio exacto (más lento, se vuelve a codificar)", "精确起点（较慢，会重新编码）",
                                   "Точное начало (медленнее, с перекодированием)", "Início exato (mais lento, recodifica)", "Awal tepat (lebih lambat, dikodekan ulang)", "Bắt đầu chính xác (chậm hơn, mã hóa lại)"), "bool", "false")])])

# --- yt-dlp --------------------------------------------------------------------------------------
x = Texts()
write(
    "yt-dlp", "yt-dlp · Video Downloads", "1.0.0", "Media", None,
    t("Downloads videos and music from more than a thousand websites with yt-dlp. Copy the link, long press the folder where you want it and choose the quality, or only the sound in MP3 or M4A; also whole lists and subtitles. It keeps itself up to date, because websites change often. Download only what is yours or what you have permission for. The yt-dlp command stays in the terminal too.",
      "Descarga vídeos y música de más de mil webs con yt-dlp. Copia el enlace, mantén pulsada la carpeta donde lo quieres y elige la calidad, o solo el sonido en MP3 o M4A; también listas enteras y subtítulos. Se actualiza solo, porque las webs cambian a menudo. Descarga solo lo que sea tuyo o para lo que tengas permiso. El comando yt-dlp queda también en la terminal.",
      "使用 yt-dlp 从一千多个网站下载视频和音乐。复制链接，长按要保存的文件夹并选择画质，或仅下载 MP3、M4A 音频；也支持整个播放列表和字幕。由于网站经常变化，它会自动更新。请仅下载属于您或已获许可的内容。终端中也可使用 yt-dlp 命令。",
      "Загружает видео и музыку с более чем тысячи сайтов с помощью yt-dlp. Скопируйте ссылку, удерживайте нужную папку и выберите качество или только звук в MP3 или M4A; также целые списки и субтитры. Обновляется сам, потому что сайты часто меняются. Загружайте только своё или то, на что у вас есть разрешение. Команда yt-dlp доступна и в терминале.",
      "Baixa vídeos e músicas de mais de mil sites com o yt-dlp. Copie o link, mantenha pressionada a pasta onde o quer e escolha a qualidade, ou só o som em MP3 ou M4A; também listas inteiras e legendas. Atualiza-se sozinho, porque os sites mudam com frequência. Baixe apenas o que é seu ou o que tem permissão para baixar. O comando yt-dlp também fica no terminal.",
      "Mengunduh video dan musik dari lebih dari seribu situs dengan yt-dlp. Salin tautannya, tekan lama folder tujuan, lalu pilih kualitas, atau hanya audio dalam MP3 atau M4A; juga seluruh daftar putar dan subtitel. Memperbarui diri sendiri karena situs sering berubah. Unduh hanya milik Anda atau yang Anda punya izinnya. Perintah yt-dlp juga tersedia di terminal.",
      "Tải video và nhạc từ hơn một nghìn trang web bằng yt-dlp. Sao chép liên kết, nhấn giữ thư mục muốn lưu rồi chọn chất lượng, hoặc chỉ lấy âm thanh MP3 hay M4A; cả danh sách phát và phụ đề. Tự cập nhật vì các trang web hay thay đổi. Chỉ tải nội dung của bạn hoặc bạn được phép tải. Lệnh yt-dlp cũng có trong terminal."),
    {"runtime": "linux", "downloadMb": 67, "packages": ["python3", "ffmpeg", "quickjs"],
     "install": """base=https://github.com/yt-dlp/yt-dlp/releases/latest/download
folder=$(mktemp -d)
curl -fsSL -o "$folder/yt-dlp" "$base/yt-dlp"
curl -fsSL -o "$folder/sums" "$base/SHA2-256SUMS"
sum=$(sed -n 's/^\\([0-9a-f]*\\)  *yt-dlp$/\\1/p' "$folder/sums")
echo "$sum  $folder/yt-dlp" | sha256sum -c - > /dev/null
mkdir -p /root/.local/bin /root/.om-yt-dlp
chmod 755 "$folder/yt-dlp"
mv "$folder/yt-dlp" /root/.local/bin/yt-dlp
rm -f "$folder/sums"
rmdir "$folder"
touch /root/.om-yt-dlp/checked
""" + program("download", "yt-dlp.sh"),
     "version": "yt-dlp --version", "files": ["/root/.om-yt-dlp", "/root/.cache/yt-dlp", "/root/.local/bin/yt-dlp", "/root/.local/bin/download"],
     "commands": {"yt-dlp": "/root/.local/bin/yt-dlp", "download": "/root/.local/bin/download"}},
    x, (),
    [action(x, "download", t("Download a video here", "Descargar un vídeo aquí", "下载视频到此处", "Загрузить видео сюда", "Baixar um vídeo aqui", "Unduh video ke sini", "Tải video vào đây"),
            "download {input.link} {input.quality} {input.list} {input.subtitles}", None,
            [setting(x, "link", t("Link", "Enlace", "链接", "Ссылка", "Link", "Tautan", "Liên kết"), "link"),
             setting(x, "quality", t("Quality", "Calidad", "质量", "Качество", "Qualidade", "Kualitas", "Chất lượng"), "select", "1080",
                     {"best": t("The best", "La mejor", "最佳", "Лучшее", "A melhor", "Terbaik", "Tốt nhất"), "1080": same("1080p"), "720": same("720p"), "480": same("480p"),
                      "mp3": t("Only the sound (MP3)", "Solo el sonido (MP3)", "仅音频 (MP3)", "Только звук (MP3)", "Só o som (MP3)", "Hanya audio (MP3)", "Chỉ âm thanh (MP3)"),
                      "m4a": t("Only the sound (M4A)", "Solo el sonido (M4A)", "仅音频 (M4A)", "Только звук (M4A)", "Só o som (M4A)", "Hanya audio (M4A)", "Chỉ âm thanh (M4A)")}),
             setting(x, "list", t("The whole list", "La lista entera", "整个播放列表", "Весь список", "A lista inteira", "Seluruh daftar putar", "Cả danh sách phát"), "bool", "false"),
             setting(x, "subtitles", t("With subtitles", "Con subtítulos", "包含字幕", "С субтитрами", "Com legendas", "Dengan subtitel", "Kèm phụ đề"), "bool", "false")])])

# --- Il2Cpp --------------------------------------------------------------------------------------
x = Texts()
IL2CPP = [
    setting(x, "output", t("What to get", "Qué sacar", "提取内容", "Что извлечь", "O que extrair", "Yang diambil", "Nội dung cần lấy"), "select", "classes",
            {"classes": t("The classes (dump.cs)", "Las clases (dump.cs)", "类 (dump.cs)", "Классы (dump.cs)", "As classes (dump.cs)", "Kelas (dump.cs)", "Các lớp (dump.cs)"),
             "all": t("Everything: script.json, il2cpp.h, DLL…", "Todo: script.json, il2cpp.h, DLL…", "全部：script.json、il2cpp.h、DLL…", "Всё: script.json, il2cpp.h, DLL…", "Tudo: script.json, il2cpp.h, DLL…",
                      "Semua: script.json, il2cpp.h, DLL…", "Tất cả: script.json, il2cpp.h, DLL…"),
             "split": t("One file per class", "Un archivo por clase", "每个类一个文件", "По файлу на класс", "Um arquivo por classe", "Satu file per kelas", "Mỗi lớp một tệp"),
             "code": t("With the code of the methods (experimental)", "Con el código de los métodos (experimental)", "包含方法代码（实验性）", "С кодом методов (экспериментально)",
                       "Com o código dos métodos (experimental)", "Dengan kode metode (eksperimental)", "Kèm mã của phương thức (thử nghiệm)")}),
    setting(x, "game", t("Kind of game", "Tipo de juego", "游戏类型", "Тип игры", "Tipo de jogo", "Jenis gim", "Loại trò chơi"), "select", "auto",
            {"auto": t("Automatic", "Automático", "自动", "Автоматически", "Automático", "Otomatis", "Tự động"), "codm": same("Call of Duty: Mobile (CODM)")}),
    setting(x, "filter", t("Only these classes", "Solo estas clases", "仅限这些类", "Только эти классы", "Só estas classes", "Hanya kelas ini", "Chỉ các lớp này"), "string", "",
            description=t("PlayerController or Assembly-CSharp.dll, separated by spaces. Empty: all", "PlayerController o Assembly-CSharp.dll, separadas por espacios. Vacío: todas",
                          "PlayerController 或 Assembly-CSharp.dll，用空格分隔。留空：全部", "PlayerController или Assembly-CSharp.dll, через пробел. Пусто: все",
                          "PlayerController ou Assembly-CSharp.dll, separadas por espaços. Vazio: todas", "PlayerController atau Assembly-CSharp.dll, dipisah spasi. Kosong: semua",
                          "PlayerController hoặc Assembly-CSharp.dll, cách nhau bằng dấu cách. Để trống: tất cả"))]
GET = t("Get the Il2Cpp classes", "Sacar las clases Il2Cpp", "提取 Il2Cpp 类", "Извлечь классы Il2Cpp", "Extrair as classes Il2Cpp", "Ambil kelas Il2Cpp", "Lấy các lớp Il2Cpp")
write(
    "il2cpp-dumper", "Il2Cpp Dumper (Rodroid)", "1.0.0", "Reverse engineering",
    {"name": "il2cpp-dumper-rs", "author": "rodroidmods", "url": "https://github.com/rodroidmods/il2cpp-dumper-rs", "license": "GPL-3.0"},
    t("The classes, fields and methods of a game made with Unity (Il2Cpp), with the address of each one. Long press its .apk, .xapk, .apks or .apkm and it finds what it needs, also in split apps; or a libil2cpp.so or global-metadata.dat, on its own or with the other one that you choose. It leaves a folder with dump.cs, which opens in the editor, and if you want also script.json, il2cpp.h and the DLLs for Ghidra, IDA or dnSpy. The games with an encrypted class list cannot be read.",
      "Las clases, campos y métodos de un juego hecho con Unity (Il2Cpp), con la dirección de cada uno. Mantén pulsado su .apk, .xapk, .apks o .apkm y encuentra lo que necesita, también en apps divididas; o un libil2cpp.so o global-metadata.dat, solo o con el otro que tú elijas. Deja una carpeta con dump.cs, que se abre en el editor, y si quieres también script.json, il2cpp.h y las DLL para Ghidra, IDA o dnSpy. Los juegos con la lista de clases cifrada no se pueden leer.",
      "显示用 Unity (Il2Cpp) 制作的游戏的类、字段和方法，以及各自的地址。长按 .apk、.xapk、.apks 或 .apkm，即可自动找到所需文件（也支持拆分应用）；也可长按 libil2cpp.so 或 global-metadata.dat，另一个文件会自动查找或由您选择。生成的文件夹包含可在编辑器中打开的 dump.cs，还可选择生成 script.json、il2cpp.h 以及用于 Ghidra、IDA 或 dnSpy 的 DLL。类列表已加密的游戏无法读取。",
      "Классы, поля и методы игры, сделанной на Unity (Il2Cpp), с адресом каждого. Удерживайте .apk, .xapk, .apks или .apkm, и плагин сам найдёт всё нужное, в том числе в разделённых приложениях; или libil2cpp.so либо global-metadata.dat — отдельно или со вторым файлом, который вы выберете. Остаётся папка с dump.cs, который открывается в редакторе, а при желании также script.json, il2cpp.h и DLL для Ghidra, IDA или dnSpy. Игры с зашифрованным списком классов прочитать нельзя.",
      "As classes, campos e métodos de um jogo feito com Unity (Il2Cpp), com o endereço de cada um. Mantenha pressionado o .apk, .xapk, .apks ou .apkm e ele encontra o que precisa, também em apps divididos; ou um libil2cpp.so ou global-metadata.dat, sozinho ou com o outro que você escolher. Deixa uma pasta com dump.cs, que abre no editor, e se quiser também script.json, il2cpp.h e as DLLs para Ghidra, IDA ou dnSpy. Jogos com a lista de classes criptografada não podem ser lidos.",
      "Kelas, field, dan metode gim buatan Unity (Il2Cpp), lengkap dengan alamatnya. Tekan lama .apk, .xapk, .apks, atau .apkm dan plugin menemukan yang dibutuhkan, juga di aplikasi terpisah; atau libil2cpp.so atau global-metadata.dat, sendiri atau dengan pasangannya yang Anda pilih. Hasilnya folder berisi dump.cs yang terbuka di editor, dan bila mau juga script.json, il2cpp.h, serta DLL untuk Ghidra, IDA, atau dnSpy. Gim dengan daftar kelas terenkripsi tidak dapat dibaca.",
      "Các lớp, trường và phương thức của trò chơi làm bằng Unity (Il2Cpp), kèm địa chỉ của từng mục. Nhấn giữ tệp .apk, .xapk, .apks hoặc .apkm, plugin tự tìm phần cần thiết, cả trong ứng dụng bị chia nhỏ; hoặc libil2cpp.so hay global-metadata.dat, một mình hoặc cùng tệp còn lại do bạn chọn. Kết quả là thư mục có dump.cs mở trong trình soạn thảo, và nếu muốn thêm script.json, il2cpp.h cùng các DLL cho Ghidra, IDA hoặc dnSpy. Không thể đọc trò chơi có danh sách lớp bị mã hóa."),
    {"runtime": "linux", "downloadMb": 8, "packages": ["unzip"],
     "install": """home=/root/.om-il2cpp
mkdir -p "$home"
case $(uname -m) in
    aarch64) sum=e552f281ebadd19cd1b5b2df859c3c892699fd60c55182b0e767cbdd9e5b14b9 ;;
    x86_64) sum=f41c9b68f0e071ca4fd82682791ad721322e15fa554493af15768ffd609c5634 ;;
esac
curl -fsSL -o "$home/new.gz" "https://github.com/uamo11/OpenManager-Plugins/releases/download/il2cpp-8.5.0/il2cpp-dumper-$(uname -m).gz"
echo "$sum  $home/new.gz" | sha256sum -c - > /dev/null
gunzip -c "$home/new.gz" > "$home/il2cpp-dumper"
rm -f "$home/new.gz"
chmod 755 "$home/il2cpp-dumper"
""" + program("il2cpp", "il2cpp.sh"),
     "version": "il2cpp --version", "files": ["/root/.om-il2cpp", "/root/.local/bin/il2cpp"],
     "commands": {"il2cpp": "/root/.local/bin/il2cpp", "il2cpp-dumper": "/root/.om-il2cpp/il2cpp-dumper"}},
    x, (),
    [action(x, "classes", GET, "il2cpp {path} '' {input.output} {input.game} {input.filter}", "apk xapk apks apkm", IL2CPP),
     action(x, "pair", GET, "il2cpp {path} {input.other} {input.output} {input.game} {input.filter}", "so dat",
            [setting(x, "other", t("The other file: global-metadata.dat or libil2cpp.so", "El otro archivo: global-metadata.dat o libil2cpp.so", "另一个文件：global-metadata.dat 或 libil2cpp.so",
                                     "Второй файл: global-metadata.dat или libil2cpp.so", "O outro arquivo: global-metadata.dat ou libil2cpp.so",
                                     "File lainnya: global-metadata.dat atau libil2cpp.so", "Tệp còn lại: global-metadata.dat hoặc libil2cpp.so"), "file", "",
                       description=t("Empty: the one in the same folder", "Vacío: el de la misma carpeta", "留空：同一文件夹中的文件", "Пусто: из той же папки",
                                     "Vazio: o da mesma pasta", "Kosong: yang ada di folder yang sama", "Để trống: tệp trong cùng thư mục")), *IL2CPP])])

# --- R2 Decompiler -------------------------------------------------------------------------------
x = Texts()
PROGRAMS = "so elf dll exe wasm"
FUNCTION = [setting(x, "function", t("Function", "Función", "函数", "Функция", "Função", "Fungsi", "Hàm"), "string", "",
                    description=t("Its name or its address: main, JNI_OnLoad, 0x1a2b0. The report has the list.", "Su nombre o su dirección: main, JNI_OnLoad, 0x1a2b0. La lista está en el informe.",
                                  "函数的名称或地址：main、JNI_OnLoad、0x1a2b0。列表在报告中。", "Её имя или адрес: main, JNI_OnLoad, 0x1a2b0. Список есть в отчёте.",
                                  "O nome ou o endereço: main, JNI_OnLoad, 0x1a2b0. A lista está no relatório.", "Nama atau alamatnya: main, JNI_OnLoad, 0x1a2b0. Daftarnya ada di laporan.",
                                  "Tên hoặc địa chỉ: main, JNI_OnLoad, 0x1a2b0. Danh sách có trong báo cáo."))]
write(
    "r2-decompiler", "R2 Decompiler (radare2)", "1.0.0", "Reverse engineering",
    {"name": "radare2 + r2ghidra", "author": "radareorg", "url": "https://github.com/radareorg/radare2", "license": "LGPL-3.0"},
    t("Looks inside programs and native libraries on the phone, without sending them anywhere: .so, .elf, .dll, .exe and .wasm. Long press the file for a report with its sections, imports, exports, functions and texts, or to get a function as C code or as assembly, by its name or its address. It uses radare2 and the decompiler of Ghidra, for ARM, ARM64, x86 and x86-64; of .wasm there is assembly but not C. The code it writes is an approximation of the original. The r2om command, which answers in JSON, stays in the terminal too.",
      "Mira dentro de programas y bibliotecas nativas en el teléfono, sin enviarlos a ningún sitio: .so, .elf, .dll, .exe y .wasm. Mantén pulsado el archivo para sacar un informe con sus secciones, importaciones, exportaciones, funciones y textos, o para ver una función como código C o en ensamblador, por su nombre o su dirección. Usa radare2 y el descompilador de Ghidra, para ARM, ARM64, x86 y x86-64; de los .wasm hay ensamblador pero no C. El código que escribe es una aproximación del original. El comando r2om, que responde en JSON, queda también en la terminal.",
      "在手机上查看程序和原生库的内部，不会上传：支持 .so、.elf、.dll、.exe 和 .wasm。长按文件可生成包含节区、导入、导出、函数和文本的报告，或按名称或地址将某个函数转为 C 代码或汇编。使用 radare2 和 Ghidra 的反编译器，支持 ARM、ARM64、x86 和 x86-64；.wasm 仅提供汇编，不提供 C。生成的代码是原始代码的近似结果。终端中也可使用以 JSON 回答的 r2om 命令。",
      "Показывает, что внутри программ и нативных библиотек, прямо на телефоне, никуда их не отправляя: .so, .elf, .dll, .exe и .wasm. Удерживайте файл, чтобы получить отчёт с секциями, импортом, экспортом, функциями и текстами или увидеть функцию в виде кода на C либо ассемблера по её имени или адресу. Используются radare2 и декомпилятор Ghidra для ARM, ARM64, x86 и x86-64; для .wasm есть ассемблер, но не C. Полученный код — приближение к исходному. Команда r2om, отвечающая в JSON, доступна и в терминале.",
      "Olha dentro de programas e bibliotecas nativas no telefone, sem enviá-los a lugar nenhum: .so, .elf, .dll, .exe e .wasm. Mantenha o arquivo pressionado para obter um relatório com seções, importações, exportações, funções e textos, ou para ver uma função como código C ou em assembly, pelo nome ou pelo endereço. Usa o radare2 e o descompilador do Ghidra, para ARM, ARM64, x86 e x86-64; de .wasm há assembly, mas não C. O código gerado é uma aproximação do original. O comando r2om, que responde em JSON, também fica no terminal.",
      "Melihat isi program dan pustaka native di ponsel tanpa mengirimnya ke mana pun: .so, .elf, .dll, .exe, dan .wasm. Tekan lama file untuk membuat laporan berisi section, impor, ekspor, fungsi, dan teksnya, atau melihat sebuah fungsi sebagai kode C atau assembly berdasarkan nama atau alamatnya. Memakai radare2 dan dekompiler Ghidra untuk ARM, ARM64, x86, dan x86-64; untuk .wasm tersedia assembly, tetapi tidak C. Kode yang dihasilkan adalah perkiraan dari aslinya. Perintah r2om, yang menjawab dalam JSON, juga tersedia di terminal.",
      "Xem bên trong chương trình và thư viện gốc ngay trên điện thoại, không gửi đi đâu: .so, .elf, .dll, .exe và .wasm. Nhấn giữ tệp để tạo báo cáo gồm các phân đoạn, hàm nhập, hàm xuất, hàm và văn bản, hoặc để xem một hàm dưới dạng mã C hay hợp ngữ theo tên hoặc địa chỉ. Dùng radare2 và trình dịch ngược của Ghidra cho ARM, ARM64, x86 và x86-64; với .wasm chỉ có hợp ngữ, không có C. Mã tạo ra chỉ gần đúng với bản gốc. Lệnh r2om, trả lời bằng JSON, cũng có trong terminal."),
    {"runtime": "linux", "downloadMb": 15, "packages": ["libstdc++", "jq"],
     "install": """home=/root/.om-r2
case $(uname -m) in
    aarch64) sum=6c98b22a487e4e02ecfa87fa5911f7cd8a497ce5c9956296e3262b8defa5e913 ;;
    x86_64) sum=e8e1446c57fd0cfec80bc399f91640a055b06826c78b623f20aa6d5720fe0709 ;;
esac
rm -rf "$home.new"
mkdir -p "$home.new"
curl -fsSL -o "$home.new/r2om.tar.xz" "https://github.com/uamo11/OpenManager-Plugins/releases/download/r2-6.2.6/r2om-$(uname -m).tar.xz"
echo "$sum  $home.new/r2om.tar.xz" | sha256sum -c - > /dev/null
tar -xJf "$home.new/r2om.tar.xz" -C "$home.new"
rm -f "$home.new/r2om.tar.xz"
rm -rf "$home"
mv "$home.new" "$home"
""" + program("r2-decompiler", "r2.sh"),
     "version": "r2om --version", "files": ["/root/.om-r2", "/root/.om-r2.new", "/root/.local/bin/r2-decompiler"],
     "commands": {"r2-decompiler": "/root/.local/bin/r2-decompiler", "r2om": "/root/.om-r2/bin/r2om"}},
    x, (),
    [action(x, "report", t("Report: functions, imports, texts…", "Informe: funciones, importaciones, textos…", "报告：函数、导入、文本…", "Отчёт: функции, импорт, тексты…",
                           "Relatório: funções, importações, textos…", "Laporan: fungsi, impor, teks…", "Báo cáo: hàm, nhập, văn bản…"),
            "r2-decompiler report {path} '' {input.filter}", PROGRAMS,
            [setting(x, "filter", t("Only the functions and texts with", "Solo las funciones y textos con", "仅限包含以下内容的函数和文本", "Только функции и тексты, содержащие", "Só as funções e textos com",
                                    "Hanya fungsi dan teks dengan", "Chỉ các hàm và văn bản có"), "string", "",
                     description=t("Empty: all", "Vacío: todos", "留空：全部", "Пусто: все", "Vazio: todos", "Kosong: semua", "Để trống: tất cả"))]),
     action(x, "decompile", t("Decompile a function to C", "Descompilar una función a C", "将函数反编译为 C", "Декомпилировать функцию в C", "Descompilar uma função para C", "Dekompilasi fungsi ke C", "Dịch ngược một hàm sang C"),
            "r2-decompiler decompile {path} {input.function}", "so elf dll exe", FUNCTION),
     action(x, "disasm", t("Disassemble a function", "Desensamblar una función", "反汇编函数", "Дизассемблировать функцию", "Desmontar uma função", "Disassembly fungsi", "Phân rã một hàm thành hợp ngữ"),
            "r2-decompiler disasm {path} {input.function}", PROGRAMS, FUNCTION)])

# --- Lua -----------------------------------------------------------------------------------------
x = Texts()
write(
    "lua", "Lua 5.4", "1.0.0", "Scripting", None,
    t("Runs .lua scripts on the phone with the official Lua 5.4, which takes up less than 1 MB. Long press a script to run it, with arguments if it needs them, or open the console in any folder. It brings lfs for files and folders, cjson for JSON and lpeg for text, and its settings are in Settings → Plugins. In the terminal, lua and luac.",
      "Ejecuta scripts .lua en el teléfono con el Lua 5.4 oficial, que ocupa menos de 1 MB. Mantén pulsado un script para ejecutarlo, con argumentos si los necesita, o abre la consola en cualquier carpeta. Trae lfs para archivos y carpetas, cjson para JSON y lpeg para texto, y su configuración está en Ajustes → Plugins. En la terminal, lua y luac.",
      "使用官方 Lua 5.4 在手机上运行 .lua 脚本，占用不到 1 MB。长按脚本即可运行，可附带参数，也可在任意文件夹打开控制台。自带用于文件和文件夹的 lfs、用于 JSON 的 cjson 和用于文本的 lpeg，设置位于 设置 → 插件。终端中可使用 lua 和 luac。",
      "Запускает скрипты .lua на телефоне с официальным Lua 5.4, который занимает меньше 1 МБ. Удерживайте скрипт, чтобы запустить его, при необходимости с аргументами, или откройте консоль в любой папке. В комплекте lfs для файлов и папок, cjson для JSON и lpeg для текста; параметры — в Настройки → Плагины. В терминале — lua и luac.",
      "Executa scripts .lua no telefone com o Lua 5.4 oficial, que ocupa menos de 1 MB. Mantenha pressionado um script para executá-lo, com argumentos se precisar, ou abra o console em qualquer pasta. Traz lfs para arquivos e pastas, cjson para JSON e lpeg para texto, e suas configurações ficam em Configurações → Plugins. No terminal, lua e luac.",
      "Menjalankan skrip .lua di ponsel dengan Lua 5.4 resmi yang memakan kurang dari 1 MB. Tekan lama skrip untuk menjalankannya, dengan argumen bila perlu, atau buka konsol di folder mana pun. Dilengkapi lfs untuk file dan folder, cjson untuk JSON, dan lpeg untuk teks; setelannya ada di Setelan → Plugin. Di terminal, lua dan luac.",
      "Chạy tập lệnh .lua trên điện thoại bằng Lua 5.4 chính thức, chiếm chưa đến 1 MB. Nhấn giữ tập lệnh để chạy, kèm đối số nếu cần, hoặc mở bảng điều khiển trong bất kỳ thư mục nào. Có sẵn lfs cho tệp và thư mục, cjson cho JSON và lpeg cho văn bản; cài đặt nằm ở Cài đặt → Plugin. Trong cửa sổ dòng lệnh: lua và luac."),
    {"runtime": "android", "downloadMb": 1, "release": "https://github.com/uamo11/OpenManager-Plugins/releases/download/lua-5.4.9.1/{abi}.json",
     "commands": {"lua": "lua", "luac": "luac"}},
    x,
    [setting(x, "arguments", t("Arguments of the scripts", "Argumentos de los scripts", "脚本参数", "Аргументы скриптов", "Argumentos dos scripts", "Argumen skrip", "Đối số của tập lệnh"), "string",
             description=t("The ones that every script gets when it is run without asking for others.", "Los que recibe cada script al ejecutarlo sin pedir otros.", "直接运行脚本时传入的参数。",
                           "Их получает каждый скрипт при запуске без запроса других.", "Os que cada script recebe ao ser executado sem pedir outros.",
                           "Yang diterima setiap skrip saat dijalankan tanpa meminta yang lain.", "Đối số mà mỗi tập lệnh nhận khi chạy mà không hỏi thêm.")),
     setting(x, "console", t("Stay in the console at the end", "Quedarse en la consola al terminar", "结束后停留在控制台", "Оставаться в консоли после завершения", "Ficar no console ao terminar",
                             "Tetap di konsol setelah selesai", "Ở lại bảng điều khiển khi kết thúc"), "bool", "false",
             description=t("With what the script left in memory, to go on by hand.", "Con lo que el script dejó en memoria, para seguir a mano.", "保留脚本在内存中的内容，便于继续手动操作。",
                           "С тем, что скрипт оставил в памяти, чтобы продолжить вручную.", "Com o que o script deixou na memória, para continuar à mão.",
                           "Dengan yang ditinggalkan skrip di memori, untuk dilanjutkan manual.", "Với những gì tập lệnh để lại trong bộ nhớ, để tiếp tục thủ công.")),
     setting(x, "warnings", t("Show Lua's warnings (-W)", "Mostrar los avisos de Lua (-W)", "显示 Lua 警告 (-W)", "Показывать предупреждения Lua (-W)", "Mostrar os avisos do Lua (-W)",
                              "Tampilkan peringatan Lua (-W)", "Hiện cảnh báo của Lua (-W)"), "bool", "false")],
    [action(x, "run", t("Run", "Ejecutar", "运行", "Запустить", "Executar", "Jalankan", "Chạy"), lua("setting"), "lua luac"),
     action(x, "arguments", t("Run with arguments…", "Ejecutar con argumentos…", "带参数运行…", "Запустить с аргументами…", "Executar com argumentos…", "Jalankan dengan argumen…", "Chạy với đối số…"),
            lua("input"), "lua luac",
            [setting(x, "arguments", t("Arguments of the scripts", "Argumentos de los scripts", "脚本参数", "Аргументы скриптов", "Argumentos dos scripts", "Argumen skrip", "Đối số của tập lệnh"), "string")]),
     action(x, "check", t("Check without running it", "Comprobar sin ejecutarlo", "仅检查，不运行", "Проверить без запуска", "Verificar sem executar", "Periksa tanpa menjalankan", "Kiểm tra mà không chạy"),
            "luac -p {path} && echo ✓ {name}", "lua"),
     action(x, "console", t("Lua console here", "Consola de Lua aquí", "在此打开 Lua 控制台", "Консоль Lua здесь", "Console Lua aqui", "Konsol Lua di sini", "Bảng điều khiển Lua tại đây"), "lua")])

# --- Cloud ---------------------------------------------------------------------------------------
write(
    "cloud", "Cloud Drives (rclone)", "1.0.0", "Network", None,
    t("Your cloud drives as one more storage of OpenManager: browse, open, copy and move files without downloading everything. Dropbox, OneDrive, MEGA, pCloud, Box, Yandex Disk and the more than 70 services of rclone. Google Drive needs an own Google client ID, free but with several steps. You sign in on the website of each service; the access stays on this phone and is deleted with the plugin.",
      "Tus nubes como un almacenamiento más de OpenManager: explora, abre, copia y mueve archivos sin descargarlo todo. Dropbox, OneDrive, MEGA, pCloud, Box, Yandex Disk y los más de 70 servicios de rclone. Google Drive necesita un ID de cliente de Google propio, gratis pero con varios pasos. Inicias sesión en la web de cada servicio; el acceso se queda en este teléfono y se borra con el plugin.",
      "将云盘作为 OpenManager 的存储使用：无需全部下载即可浏览、打开、复制和移动文件。支持 Dropbox、OneDrive、MEGA、pCloud、Box、Yandex Disk 以及 rclone 的 70 多种服务。Google Drive 需要您自己的 Google 客户端 ID，免费但步骤较多。在各服务的网站上登录；访问权限仅保存在本机，并随插件一起删除。",
      "Ваши облака как ещё одно хранилище OpenManager: просматривайте, открывайте, копируйте и перемещайте файлы, не загружая всё. Dropbox, OneDrive, MEGA, pCloud, Box, Яндекс Диск и более 70 сервисов rclone. Для Google Drive нужен собственный идентификатор клиента Google — бесплатно, но в несколько шагов. Вход выполняется на сайте сервиса; доступ хранится на этом телефоне и удаляется вместе с плагином.",
      "Suas nuvens como mais um armazenamento do OpenManager: navegue, abra, copie e mova arquivos sem baixar tudo. Dropbox, OneDrive, MEGA, pCloud, Box, Yandex Disk e os mais de 70 serviços do rclone. O Google Drive precisa de um ID de cliente do Google próprio, grátis mas com vários passos. Você entra no site de cada serviço; o acesso fica neste telefone e é apagado com o plugin.",
      "Cloud Anda sebagai penyimpanan tambahan OpenManager: jelajahi, buka, salin, dan pindahkan file tanpa mengunduh semuanya. Dropbox, OneDrive, MEGA, pCloud, Box, Yandex Disk, dan lebih dari 70 layanan rclone. Google Drive memerlukan ID klien Google sendiri, gratis tetapi dengan beberapa langkah. Anda masuk di situs tiap layanan; akses tersimpan di ponsel ini dan dihapus bersama plugin.",
      "Các đám mây của bạn như một bộ nhớ nữa trong OpenManager: duyệt, mở, sao chép và di chuyển tệp mà không cần tải hết. Dropbox, OneDrive, MEGA, pCloud, Box, Yandex Disk và hơn 70 dịch vụ của rclone. Google Drive cần ID khách Google riêng, miễn phí nhưng qua vài bước. Bạn đăng nhập trên trang của từng dịch vụ; quyền truy cập chỉ lưu trên điện thoại này và bị xóa cùng plugin."),
    {"runtime": "linux", "ui": "cloud", "downloadMb": 37, "packages": ["rclone"], "install": "mkdir -p /root/.config/rclone",
     "version": "rclone version | head -n 1", "files": ["/root/.config/rclone", "/root/.cache/rclone"], "commands": {"rclone": "/usr/bin/rclone"}})

# --- Voices --------------------------------------------------------------------------------------
write(
    "voices", "Offline Voices", "1.0.0", "Accessibility", None,
    t("Natural voices that read aloud without a connection. Download only the ones you want, in more than 30 languages, listen to them and use them in every app that speaks: in Android's settings choose OpenManager as the preferred text-to-speech engine. They are the voices of Piper with the engine sherpa-onnx, both open source. The text is never sent anywhere.",
      "Voces naturales que leen en voz alta sin conexión. Descarga solo las que quieras, en más de 30 idiomas, escúchalas y úsalas en todas las apps que hablan: en los ajustes de Android elige OpenManager como motor de texto a voz preferido. Son las voces de Piper con el motor sherpa-onnx, ambos de código abierto. El texto nunca se envía a ningún sitio.",
      "无需联网即可朗读的自然语音。支持 30 多种语言，只需下载想要的语音，试听并在所有会朗读的应用中使用：在 Android 设置中将 OpenManager 选为首选文字转语音引擎。语音来自 Piper，引擎为 sherpa-onnx，均为开源。文本绝不会被发送。",
      "Естественные голоса, которые читают вслух без подключения. Загружайте только нужные, более чем на 30 языках, слушайте и используйте во всех говорящих приложениях: в настройках Android выберите OpenManager как предпочитаемый синтезатор речи. Это голоса Piper с движком sherpa-onnx, оба с открытым кодом. Текст никуда не отправляется.",
      "Vozes naturais que leem em voz alta sem conexão. Baixe só as que quiser, em mais de 30 idiomas, ouça-as e use-as em todos os apps que falam: nas configurações do Android, escolha o OpenManager como mecanismo de texto para fala preferido. São as vozes do Piper com o motor sherpa-onnx, ambos de código aberto. O texto nunca é enviado a lugar nenhum.",
      "Suara alami yang membaca nyaring tanpa koneksi. Unduh hanya yang Anda inginkan, dalam lebih dari 30 bahasa, dengarkan, dan pakai di semua aplikasi yang berbicara: di setelan Android pilih OpenManager sebagai mesin text-to-speech pilihan. Suaranya dari Piper dengan mesin sherpa-onnx, keduanya sumber terbuka. Teks tidak pernah dikirim ke mana pun.",
      "Giọng đọc tự nhiên không cần mạng. Chỉ tải những giọng bạn muốn, hơn 30 ngôn ngữ, nghe thử và dùng trong mọi ứng dụng biết nói: trong cài đặt Android, chọn OpenManager làm công cụ chuyển văn bản thành giọng nói ưu tiên. Đây là giọng của Piper với bộ máy sherpa-onnx, đều là mã nguồn mở. Văn bản không bao giờ được gửi đi."),
    {"runtime": "android", "ui": "voices", "downloadMb": 19, "release": "https://github.com/uamo11/OpenManager-Plugins/releases/download/voices-1.13.8/{abi}.json",
     "commands": {"om-voices": "libsherpa-onnx-jni.so"}})
