# Free Research Paper Finder (Python + PyQt5)

A modern Windows desktop application to search **open-access research papers** from sources like **arXiv** and **PubMed**, with features like history, dark mode, CSV/BibTeX export, and more.

---

## ✨ Features

✔ Search research papers by **keywords + year range**  
✔ Supports **up to 1000 results** (based on availability)  
✔ Sources: **arXiv API**, **PubMed API**  
✔ Displays:
- Title
- Authors
- Year
- Source
- Abstract
- Page URL
- PDF URL (if available)

✔ Double-click link → opens in browser  
✔ Export results to **CSV** or **BibTeX**  
✔ **Search history stored in SQLite DB**  
✔ **Dark / Light theme** toggle  
✔ Smooth UI (thread-based search, no freezing)

---

## 🖥 Tech Stack

| Component | Technology |
|----------|------------|
| Language | Python |
| UI | PyQt5 |
| Networking | requests |
| Database | SQLite |

---

## 📦 Installation

### 1) Clone this repository
```bash
git clone https://github.com/YOUR-USERNAME/free-research-paper-finder.git
cd free-research-paper-finder
