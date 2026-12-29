<div align="center">

<img src="docs/logo.png" width="110" alt="Memory Monitor logo">

# Memory Monitor

**اعرف أي برنامج ياكل الرامات والذاكرة الافتراضية**<br>
**See which apps are using your RAM and virtual memory**

[![Release](https://img.shields.io/github/v/release/TechnoAfandi/Memory-Monitor?style=for-the-badge&color=2ecc71)](https://github.com/TechnoAfandi/Memory-Monitor/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/TechnoAfandi/Memory-Monitor/total?style=for-the-badge&color=f5a623)](https://github.com/TechnoAfandi/Memory-Monitor/releases)
[![Python](https://img.shields.io/badge/Python-3.8%2B-3776ab?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/github/license/TechnoAfandi/Memory-Monitor?style=for-the-badge&color=22c55e)](LICENSE)

[**⬇️ تحميل / Download**](https://github.com/TechnoAfandi/Memory-Monitor/releases/latest) · [العربية](#العربية) · [English](#english)

<img src="docs/screenshot.png" alt="Memory Monitor" width="860">

</div>

---

<div dir="rtl">

## العربية

**Memory Monitor** يعرض لك استهلاك الرامات والذاكرة الافتراضية لكل برنامج لحظة بلحظة. مفيد لما اللعبة تهنّج أو تقفل لوحدها بسبب نقص الذاكرة.

### ✨ المميزات

- **📊 ثلاث بطاقات:** الرامات، والذاكرة المحجوزة (Committed)، وملف الصفحات (Page File).
- **📈 رسم بياني** لآخر دقائق من استهلاك الرامات والذاكرة الافتراضية.
- **📋 تبويبان:** استهلاك الرامات، والذاكرة الافتراضية لكل برنامج.
- **🧩 تجميع حسب البرنامج:** كل عمليات Chrome مثلًا في سطر واحد.
- **🔎 بحث** وإخفاء البرامج الصغيرة تحت حجم تختاره.
- **🖱️ كليك يمين على أي سطر:** إنهاء العملية، أو فتح مكان الملف، أو نسخ السطر.

### 📥 التحميل والتشغيل

1. حمّل **`MemoryMonitor-x.x.x.exe`** من صفحة [**الإصدارات (Releases)**](https://github.com/TechnoAfandi/Memory-Monitor/releases/latest).
2. شغّله مباشرة، بدون تثبيت ولا بايثون.

> [!NOTE]
> البرنامج غير موقّع رقميًا، فممكن تظهر لك رسالة Windows SmartScreen. اضغط **More info** ثم **Run anyway**.

</div>

---

## English

**Memory Monitor** shows live RAM and virtual memory use for every app. It's handy when a game stutters or crashes because the PC is running out of memory.

### ✨ Features

- **📊 Three gauges:** physical RAM, committed (virtual) memory, and the page file.
- **📈 History graph** of RAM and commit use over the last few minutes.
- **📋 Two tabs:** RAM usage and virtual memory per app.
- **🧩 Group by app:** all of Chrome's processes on one row, for example.
- **🔎 Search**, and hide apps below a size you choose.
- **🖱️ Right-click a row** to end the process, open its file location, or copy the row.

### 📥 Download & run

1. Download **`MemoryMonitor-x.x.x.exe`** from the [**Releases**](https://github.com/TechnoAfandi/Memory-Monitor/releases/latest) page.
2. Run it. There's nothing to install, and you don't need Python.

> [!NOTE]
> The app isn't code-signed, so Windows SmartScreen may warn you. Click **More info**, then **Run anyway**.

### 🛠️ Run from source

You need Python 3.8 or newer.

```powershell
pip install -r requirements.txt
python memory_monitor.py
```

To build the exe:

```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --name "Memory Monitor" memory_monitor.py
```

---

<div align="center">

Made by **[Techno Afandi](https://technoafandi.com/)** · [All projects](https://github.technoafandi.com/) · MIT License

</div>
