import os
import json
import math
import glob
import requests
from datetime import datetime, timedelta
from fpdf import FPDF

BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
HTML_FILE = os.path.join(BASE_DIR, "dashboard.html")
ARCHIVE_FILE = os.path.join(BASE_DIR, "ledger_30days_archive.json")
NTFY_TOPIC = "Start_Trading_Bot0526"

def safe_num(val, default=0.0):
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except Exception:
        return default

def extract_date_str(row):
    """Finds date from any possible key in row, or defaults to today's YYYY-MM-DD."""
    for k in ["date", "Date", "invest_date", "entry_date", "timestamp", "time", "Time", "created_at"]:
        val = row.get(k)
        if val and isinstance(val, str):
            val = val.strip()
            if len(val) >= 10 and val[4] == "-" and val[7] == "-":
                return val[:10]
    return datetime.now().strftime("%Y-%m-%d")

def send_ntfy_alert(title, message):
    try:
        requests.post(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=message.encode('utf-8'),
            headers={"Title": title, "Priority": "high", "Tags": "white_check_mark"},
            timeout=3
        )
    except Exception:
        pass

def find_all_ledger_jsons():
    found = []
    for fpath in glob.glob(os.path.join(BASE_DIR, "*.json")):
        if os.path.basename(fpath) == "ledger_30days_archive.json":
            continue
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                keys = {k.lower() for k in data[0].keys()}
                if ("symbol" in keys or "entry" in keys) and ("status" in keys or "target" in keys):
                    found.append((fpath, data))
            elif isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, list) and len(v) > 0 and isinstance(v[0], dict):
                        sub_keys = {sk.lower() for sk in v[0].keys()}
                        if "symbol" in sub_keys and ("status" in sub_keys or "entry" in sub_keys):
                            found.append((fpath, data))
                            break
        except Exception:
            pass
    return found

def merge_and_keep_30_days(current_rows):
    cutoff_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    archive = []
    if os.path.exists(ARCHIVE_FILE):
        try:
            with open(ARCHIVE_FILE, "r", encoding="utf-8") as f:
                archive = json.load(f)
        except Exception:
            archive = []

    merged_map = {}
    for r in archive + current_rows:
        dt = extract_date_str(r)
        if dt < cutoff_date:
            continue
        r["date"] = dt  # Guarantee date field is always populated
        sym = str(r.get("symbol") or r.get("Symbol") or "")
        entry = round(safe_num(r.get("entry") or r.get("Entry")), 2)
        qty = int(safe_num(r.get("qty") or r.get("Qty"), 1))
        r["invested_amount"] = round(entry * qty, 2)
        key = f"{dt}_{sym}_{entry}"
        merged_map[key] = r

    sorted_rows = sorted(
        merged_map.values(),
        key=lambda x: str(x.get("date") or ""),
        reverse=True
    )

    try:
        with open(ARCHIVE_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted_rows, f, indent=2)
    except Exception:
        pass

    return sorted_rows

def export_selected_date_pdf(all_rows, target_date=None):
    if not all_rows:
        return
    if not target_date:
        target_date = datetime.now().strftime("%Y-%m-%d")

    date_rows = [r for r in all_rows if extract_date_str(r) == target_date]
    if not date_rows:
        return

    pdf_path = os.path.join(BASE_DIR, f"Paper_Trading_Ledger_{target_date}.pdf")
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()

    pdf.set_fill_color(15, 29, 54)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 12, f"Investment & Profit/Loss Report - Date: {target_date}", border=0, ln=True, align="C", fill=True)
    pdf.ln(4)

    headers = ["Invest Date", "Stock", "Buy Price", "Qty", "Invested Amount", "Current Price", "SL / Target", "Status", "Profit / Loss"]
    widths = [26, 30, 24, 15, 34, 26, 38, 44, 30]

    pdf.set_fill_color(24, 43, 77)
    pdf.set_text_color(125, 211, 252)
    pdf.set_font("Helvetica", "B", 9.5)
    for h, w in zip(headers, widths):
        pdf.cell(w, 9, h, border=1, align="C", fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 9)
    total_invested = 0.0
    total_pnl = 0.0
    for r in date_rows:
        dt = extract_date_str(r)
        sym = str(r.get("symbol") or r.get("Symbol") or "")
        entry = safe_num(r.get("entry") or r.get("Entry"))
        qty = int(safe_num(r.get("qty") or r.get("Qty"), 1))
        inv_amt = round(entry * qty, 2)
        sl = safe_num(r.get("stop_loss") or r.get("Stop Loss") or r.get("sl"))
        tgt = safe_num(r.get("target") or r.get("Target"))
        curr = safe_num(r.get("current") or r.get("Current"), entry)
        status = str(r.get("status") or r.get("Status") or "OPEN")
        pnl = safe_num(r.get("pnl") or r.get("P&L"))

        total_invested += inv_amt
        total_pnl += pnl

        if "WIN" in status.upper() or "TARGET" in status.upper():
            pdf.set_fill_color(220, 252, 231)
            pdf.set_text_color(21, 128, 61)
        elif "LOSS" in status.upper() or "SL" in status.upper():
            pdf.set_fill_color(254, 226, 226)
            pdf.set_text_color(185, 28, 28)
        else:
            pdf.set_fill_color(248, 250, 252)
            pdf.set_text_color(15, 23, 42)

        vals = [dt, sym, f"{entry:.2f}", str(qty), f"{inv_amt:.2f}", f"{curr:.2f}", f"{sl:.1f} / {tgt:.1f}", status, f"{pnl:+.2f}"]
        for val, w in zip(vals, widths):
            pdf.cell(w, 8, val, border=1, align="C", fill=True)
        pdf.ln()

    # Summary Row: Total Invested + Total Profit/Loss
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(15, 29, 54)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(sum(widths[:4]), 9, "TOTAL INVESTED:", border=1, align="R", fill=True)
    pdf.cell(widths[4], 9, f"{total_invested:.2f}", border=1, align="C", fill=True)
    pdf.cell(sum(widths[5:8]), 9, "NET PROFIT / LOSS:", border=1, align="R", fill=True)
    pdf.cell(widths[8], 9, f"{total_pnl:+.2f}", border=1, align="C", fill=True)

    try:
        pdf.output(pdf_path)
    except Exception:
        pass

def inject_1month_ui_and_pdf_downloader(archive_rows):
    if not os.path.exists(HTML_FILE):
        return
    try:
        with open(HTML_FILE, "r", encoding="utf-8") as f:
            html = f.read()

        html = html.replace("Latest 25", "Last 30 Days (1 Month)")

        marker_start = "<!-- PRO_1MONTH_PDF_START -->"
        marker_end = "<!-- PRO_1MONTH_PDF_END -->"
        if marker_start in html and marker_end in html:
            html = html.split(marker_start)[0] + html.split(marker_end)[1]

        archive_json = json.dumps(archive_rows, allow_nan=False)
        today_fallback = datetime.now().strftime("%Y-%m-%d")

        inject_block = f"""{marker_start}
<script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf-autotable/3.8.2/jspdf.plugin.autotable.min.js"></script>
<script>
const ARCHIVE_30_DAYS = {archive_json};
const TODAY_STR = "{today_fallback}";

function getLedgerTable() {{
  const tables = document.querySelectorAll('table');
  for (const t of tables) {{
    if ((t.innerText.includes('Stop Loss') || t.innerText.includes('SL / Target')) && t.innerText.includes('Status')) {{
      return t;
    }}
  }}
  return null;
}}

function getRowDate(r) {{
  const cand = r.date || r.Date || r.invest_date || r.entry_date || r.timestamp || r.time || '';
  if (typeof cand === 'string' && cand.length >= 10 && cand[4] === '-') return cand.slice(0, 10);
  return TODAY_STR;
}}

function populateLedgerWithInvestmentDetails() {{
  const ledgerTable = getLedgerTable();
  if (!ledgerTable) return;

  // Update Table Header to include Invest Date, Stock, Buy Price, Qty, Invested Amount, Current, SL/Target, Status, Profit/Loss
  const thead = ledgerTable.querySelector('thead');
  if (thead) {{
    thead.innerHTML = `<tr>
      <th>Invest Date</th>
      <th>Stock</th>
      <th>Buy Price</th>
      <th>Qty</th>
      <th>Invested Amount</th>
      <th>Current Price</th>
      <th>SL / Target</th>
      <th>Status</th>
      <th>Profit / Loss</th>
    </tr>`;
  }}

  const tbody = ledgerTable.querySelector('tbody');
  if (!tbody) return;

  // Use ARCHIVE_30_DAYS if available; otherwise read existing visible rows and enrich them with date & invested amount
  let sourceRows = ARCHIVE_30_DAYS;
  if (!sourceRows || sourceRows.length === 0) {{
    sourceRows = Array.from(tbody.querySelectorAll('tr')).map(tr => {{
      const tds = Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim());
      if (tds.length >= 9) {{
        return {{
          date: (tds[0] && tds[0].length >= 10) ? tds[0].slice(0, 10) : TODAY_STR,
          symbol: tds[1],
          entry: parseFloat(tds[2].replace(/[^0-9.-]+/g, '')) || 0,
          qty: parseInt(tds[3].replace(/[^0-9]+/g, '')) || 1,
          stop_loss: parseFloat(tds[4].replace(/[^0-9.-]+/g, '')) || 0,
          target: parseFloat(tds[5].replace(/[^0-9.-]+/g, '')) || 0,
          current: parseFloat(tds[6].replace(/[^0-9.-]+/g, '')) || 0,
          status: tds[7],
          pnl: parseFloat(tds[8].replace(/[^0-9.-]+/g, '')) || 0
        }};
      }}
      return null;
    }}).filter(Boolean);
  }}

  if (sourceRows.length === 0) return;

  let rowsHtml = '';
  sourceRows.forEach(r => {{
    const dt = getRowDate(r);
    const sym = r.symbol || r.Symbol || '';
    const isUS = !(sym.endsWith('.NS') || sym.endsWith('.BO'));
    const curSym = isUS ? '$' : '₹';

    const entry = Number(r.entry || r.Entry || 0);
    const qty = Number(r.qty || r.Qty || 1);
    const invAmt = entry * qty;
    const sl = Number(r.stop_loss || r['Stop Loss'] || r.sl || 0);
    const tgt = Number(r.target || r.Target || 0);
    const curr = Number(r.current || r.Current || entry);
    const st = r.status || r.Status || 'OPEN';
    const pnl = Number(r.pnl || r['P&L'] || 0);
    const pnlStr = (pnl >= 0 ? '+' : '-') + curSym + Math.abs(pnl).toFixed(2);

    const isWin = st.toUpperCase().includes('WIN') || st.toUpperCase().includes('TARGET');
    const isLoss = st.toUpperCase().includes('LOSS') || st.toUpperCase().includes('SL');
    const stColor = isWin ? '#10b981' : (isLoss ? '#f43f5e' : '#f59e0b');
    const pnlColor = pnl > 0 ? '#10b981' : (pnl < 0 ? '#f43f5e' : '#10b981');

    rowsHtml += `<tr>
      <td>${{dt}}</td>
      <td><strong>${{sym}}</strong></td>
      <td>${{curSym}}${{entry.toFixed(2)}}</td>
      <td>${{qty}}</td>
      <td style="color:#38bdf8;font-weight:bold;">${{curSym}}${{invAmt.toFixed(2)}}</td>
      <td>${{curSym}}${{curr.toFixed(2)}}</td>
      <td>${{curSym}}${{sl.toFixed(1)}} / ${{curSym}}${{tgt.toFixed(1)}}</td>
      <td style="color:${{stColor}};font-weight:bold;">${{st}}</td>
      <td style="color:${{pnlColor}};font-weight:bold;">${{pnlStr}}</td>
    </tr>`;
  }});
  tbody.innerHTML = rowsHtml;
}}

function downloadSelectedDatePDF() {{
  const picker = document.getElementById('ledger-date-picker');
  const selectedDate = picker ? picker.value : 'ALL';
  const ledgerTable = getLedgerTable();
  if (!ledgerTable) {{ alert('Ledger table not found!'); return; }}

  const rows = Array.from(ledgerTable.querySelectorAll('tr'));
  const headers = ['Invest Date', 'Stock', 'Buy Price', 'Qty', 'Invested Amount', 'Current Price', 'SL / Target', 'Status', 'Profit / Loss'];
  const bodyRows = [];
  let totalInvested = 0;
  let netPnl = 0;

  rows.slice(1).forEach(tr => {{
    const cells = Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim());
    if (cells.length >= 9) {{
      if (selectedDate === 'ALL' || cells[0] === selectedDate) {{
        const cleanCells = cells.map(c => c.replace(/₹/g, 'Rs.'));
        bodyRows.push(cleanCells);

        const invVal = parseFloat(cells[4].replace(/[^0-9.-]+/g, ''));
        if (!isNaN(invVal)) totalInvested += invVal;

        const pnlVal = parseFloat(cells[8].replace(/[^0-9.-]+/g, ''));
        if (!isNaN(pnlVal)) netPnl += pnlVal;
      }}
    }}
  }});

  if (bodyRows.length === 0) {{
    alert('No trades recorded on ' + selectedDate);
    return;
  }}

  bodyRows.push([
    '', '', '', 'TOTAL:',
    totalInvested.toFixed(2),
    '', '',
    'NET PROFIT/LOSS:',
    (netPnl >= 0 ? '+' : '') + netPnl.toFixed(2)
  ]);

  const {{ jsPDF }} = window.jspdf;
  const doc = new jsPDF({{ orientation: 'landscape', unit: 'mm', format: 'a4' }});

  doc.setFillColor(15, 29, 54);
  doc.rect(0, 0, 297, 20, 'F');
  doc.setTextColor(255, 255, 255);
  doc.setFontSize(14);
  const titleLabel = selectedDate === 'ALL' ? '1-Month (Last 30 Days)' : selectedDate;
  doc.text('Investment & Profit/Loss Report - ' + titleLabel, 14, 13);

  doc.autoTable({{
    head: [headers],
    body: bodyRows,
    startY: 25,
    theme: 'grid',
    headStyles: {{ fillColor: [24, 43, 77], textColor: [255, 255, 255], fontStyle: 'bold' }},
    styles: {{ fontSize: 9, halign: 'center' }},
    didParseCell: function(data) {{
      if (data.section === 'body') {{
        const rowStatus = String(data.row.raw[7] || '').toUpperCase();
        if (rowStatus.includes('WIN') || rowStatus.includes('TARGET')) {{
          data.cell.styles.fillColor = [220, 252, 231];
          data.cell.styles.textColor = [21, 128, 61];
        }} else if (rowStatus.includes('LOSS') || rowStatus.includes('SL')) {{
          data.cell.styles.fillColor = [254, 226, 226];
          data.cell.styles.textColor = [185, 28, 28];
        }} else if (rowStatus.includes('NET PROFIT')) {{
          data.cell.styles.fillColor = [15, 29, 54];
          data.cell.styles.textColor = [255, 255, 255];
          data.cell.styles.fontStyle = 'bold';
        }}
      }}
    }}
  }});

  const fileName = selectedDate === 'ALL'
    ? 'Investment_Profit_1Month_Report.pdf'
    : 'Investment_Profit_Report_' + selectedDate + '.pdf';
  doc.save(fileName);
}}

function setupLedgerControls() {{
  populateLedgerWithInvestmentDetails();
  const ledgerTable = getLedgerTable();
  if (!ledgerTable) return;

  // Gather dates from archive + visible table rows
  let dateSet = new Set(ARCHIVE_30_DAYS.map(r => getRowDate(r)).filter(Boolean));
  Array.from(ledgerTable.querySelectorAll('tbody tr')).forEach(tr => {{
    const td = tr.querySelector('td');
    if (td && td.innerText.trim().match(/^\\d{{4}}-\\d{{2}}-\\d{{2}}/)) {{
      dateSet.add(td.innerText.trim().slice(0, 10));
    }}
  }});
  if (dateSet.size === 0) dateSet.add(TODAY_STR);
  const dates = [...dateSet].sort().reverse();

  let bar = document.getElementById('ledger-export-bar');
  if (!bar) {{
    bar = document.createElement('div');
    bar.id = 'ledger-export-bar';
    bar.style.cssText = 'display:flex; align-items:center; gap:10px; margin:10px 0 12px 0; padding:10px 14px; background:#0f1d36; border:1px solid #1e325c; border-radius:8px;';

    const lbl = document.createElement('span');
    lbl.innerText = 'Select Date for PDF Report:';
    lbl.style.cssText = 'color:#7dd3fc; font-weight:bold; font-size:13.5px;';

    const sel = document.createElement('select');
    sel.id = 'ledger-date-picker';
    sel.style.cssText = 'background:#091224; color:#38bdf8; border:1px solid #38bdf8; padding:6px 12px; border-radius:6px; font-weight:bold; font-size:13px; cursor:pointer;';

    const btn = document.createElement('button');
    btn.innerText = '⬇ Download Selected Date PDF (.pdf)';
    btn.style.cssText = 'background:#f43f5e; color:#ffffff; border:none; padding:7px 16px; border-radius:6px; font-weight:bold; cursor:pointer; font-size:13px;';
    btn.onclick = downloadSelectedDatePDF;

    bar.appendChild(lbl);
    bar.appendChild(sel);
    bar.appendChild(btn);
    ledgerTable.parentNode.insertBefore(bar, ledgerTable);
  }}

  const sel = document.getElementById('ledger-date-picker');
  const prevVal = sel.value;
  sel.innerHTML = '';
  dates.forEach(d => {{
    const opt = document.createElement('option');
    opt.value = d;
    opt.text = 'Date: ' + d;
    sel.appendChild(opt);
  }});
  const allOpt = document.createElement('option');
  allOpt.value = 'ALL';
  allOpt.text = 'All 1-Month (Last 30 Days)';
  sel.appendChild(allOpt);
  if (prevVal && [...sel.options].some(o => o.value === prevVal)) {{
    sel.value = prevVal;
  }}
}}

window.addEventListener('DOMContentLoaded', setupLedgerControls);
setInterval(setupLedgerControls, 1500);
</script>
{marker_end}</body>"""

        if "</body>" in html:
            html = html.replace("</body>", inject_block)
            with open(HTML_FILE, "w", encoding="utf-8") as f:
                f.write(html)
    except Exception:
        pass

def apply_discipline_to_ledger():
    today_str = datetime.now().strftime("%Y-%m-%d")
    all_extracted_rows = []

    for fpath, data in find_all_ledger_jsons():
        try:
            rows_list = data if isinstance(data, list) else next(
                (v for v in data.values() if isinstance(v, list) and len(v) > 0 and isinstance(v[0], dict)), []
            )
            if not rows_list:
                continue

            changed = False
            for row in rows_list:
                # Ensure date field is always present in JSON
                if not row.get("date") and not row.get("Date"):
                    row["date"] = extract_date_str(row)
                    changed = True

                st = str(row.get("status") or row.get("Status") or "").upper()
                if st == "OPEN":
                    sym = row.get("symbol") or row.get("Symbol")
                    entry = safe_num(row.get("entry") or row.get("Entry"))
                    curr = safe_num(row.get("current") or row.get("Current"), entry)
                    tgt = safe_num(row.get("target") or row.get("Target"))
                    sl = safe_num(row.get("stop_loss") or row.get("Stop Loss") or row.get("sl"))
                    qty = safe_num(row.get("qty") or row.get("Qty"), 1)

                    if tgt > 0 and curr >= tgt:
                        pnl = round((tgt - entry) * qty, 2)
                        if "status" in row: row["status"] = "TARGET HIT (WIN)"
                        if "Status" in row: row["Status"] = "TARGET HIT (WIN)"
                        if "pnl" in row: row["pnl"] = pnl
                        if "P&L" in row: row["P&L"] = pnl
                        changed = True
                        send_ntfy_alert(f"TARGET HIT (WIN): {sym}", f"Exited {sym} at {tgt} | Profit: +{pnl}")

                    elif sl > 0 and curr <= sl:
                        pnl = round((sl - entry) * qty, 2)
                        if "status" in row: row["status"] = "SL HIT (LOSS)"
                        if "Status" in row: row["Status"] = "SL HIT (LOSS)"
                        if "pnl" in row: row["pnl"] = pnl
                        if "P&L" in row: row["P&L"] = pnl
                        changed = True

            closed_today = {
                (row.get("symbol") or row.get("Symbol"))
                for row in rows_list
                if extract_date_str(row) == today_str
                and ("HIT" in str(row.get("status") or row.get("Status") or "").upper()
                     or "WIN" in str(row.get("status") or row.get("Status") or "").upper())
            }

            cleaned = []
            for row in rows_list:
                sym = row.get("symbol") or row.get("Symbol")
                dt = extract_date_str(row)
                st = str(row.get("status") or row.get("Status") or "").upper()
                if dt == today_str and st == "OPEN" and sym in closed_today:
                    changed = True
                    continue
                cleaned.append(row)

            if changed:
                if isinstance(data, list):
                    with open(fpath, "w", encoding="utf-8") as f:
                        json.dump(cleaned, f, indent=2)
                else:
                    for k, v in data.items():
                        if isinstance(v, list) and v is rows_list:
                            data[k] = cleaned
                    with open(fpath, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2)

            all_extracted_rows.extend(cleaned)
        except Exception:
            pass

    archive_30 = merge_and_keep_30_days(all_extracted_rows)
    export_selected_date_pdf(archive_30, today_str)
    inject_1month_ui_and_pdf_downloader(archive_30)

if __name__ == "__main__":
    apply_discipline_to_ledger()
    print("[INVESTMENT & PROFIT PDF READY] Refresh browser (F5) now.")

