"""Offline Persian Excel exporter for MEVERD supplier rankings."""
from __future__ import annotations
import argparse, json
from collections import OrderedDict
from pathlib import Path
from typing import Any

WEIGHTS = (0.35, 0.20, 0.20, 0.15, 0.10)
CRITERIA = ("قیمت قابل مقایسه", "موجودی / ظرفیت تأمین", "اعتبار فروشنده", "حمل و شرایط فروش", "شفافیت شواهد")

def _txt(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""

def load_observations(path: str | Path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list): return "", [x for x in data if isinstance(x, dict)]
    if not isinstance(data, dict) or not isinstance(data.get("observations"), list):
        raise ValueError("input_must_be_observation_array_or_report_with_observations")
    return _txt(data.get("query")), [x for x in data["observations"] if isinstance(x, dict)]

def _classify_product_format(item, product, raw):
    """Classify only when the listing explicitly states bulk or packaged supply."""
    explicit = [
        product.get("offer_format"), product.get("packaging_type"),
        product.get("packaging"), raw.get("offer_format"),
        raw.get("packaging_type"), raw.get("packaging"),
    ]
    for value in explicit:
        if isinstance(value, str):
            token = value.strip().casefold().replace("ي", "ی").replace("ك", "ک")
            if token in {"bulk", "loose", "loose_bulk", "فله", "فله‌ای"}:
                return "فله"
            if token in {"packaged", "package", "بسته", "بسته‌بندی", "بسته بندی"}:
                return "بسته‌بندی‌شده"
    if product.get("is_bulk") is True or raw.get("is_bulk") is True:
        return "فله"
    title = " ".join(str(v) for v in (
        product.get("title"), raw.get("title"), raw.get("title_fa")
    ) if v)
    title = title.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    normalized = " ".join(title.casefold().split())
    if any(token in normalized for token in ("فله", "bulk", "loose")):
        return "فله"
    if any(token in normalized for token in (
        "بسته بندی", "بسته‌بندی", "بسته ", "پک ", "packaged", "pack of"
    )):
        return "بسته‌بندی‌شده"
    return "نامشخص"


def collect_supplier_rows(observations):
    offers, latest = [], OrderedDict()
    for item in observations:
        seller = item.get("seller")
        if not isinstance(seller, dict): continue
        sid = seller.get("id") or seller.get("identifier") or seller.get("name")
        if sid is None or not str(sid).strip(): continue
        product = item.get("product") if isinstance(item.get("product"), dict) else {}
        raw = item.get("raw") if isinstance(item.get("raw"), dict) else {}
        price = item.get("price") if isinstance(item.get("price"), dict) else {}
        row = {
            "product": _txt(product.get("title")), "product_format": _classify_product_format(item, product, raw), "seller": _txt(seller.get("name")),
            "seller_id": str(sid).strip(), "seller_city": _txt(seller.get("city")),
            "seller_price_unreliable": seller.get("price_unreliable"),
            "record_type": _txt(item.get("record_type")),
            "reported_offer_count": product.get("seller_offer_count_reported"),
            "source": _txt(item.get("source")),
            "record_id": _txt(item.get("source_record_id")), "url": _txt(item.get("source_url")) or _txt(raw.get("url")) or _txt(raw.get("web_client_absolute_url")),
            "amount": price.get("amount") if price.get("amount") is not None else product.get("source_price_raw"),
            "currency": _txt(price.get("currency")) or _txt(product.get("source_price_currency_status")) or "نامشخص", "price_kind": _txt(price.get("price_kind")) or "نامشخص",
            "unit": _txt(product.get("sale_unit")) or _txt(product.get("source_price_unit_status")) or "نامشخص",
            "package": str(product.get("package_quantity") or ""),
            "availability": _txt(item.get("availability")) or "unknown",
            "shipping": str(raw.get("shipping_cost") or raw.get("delivery_fee") or ""),
            "minimum": str(raw.get("minimum_order") or raw.get("min_order") or ""),
            "delivery": str(raw.get("delivery_time") or raw.get("shipping_time") or ""),
            "terms": str(raw.get("payment_terms") or raw.get("return_policy") or ""),
            "rating": str(seller.get("rating") or raw.get("rating") or ""),
            "reviews": str(seller.get("review_count") or raw.get("review_count") or ""),
            "observed": _txt(item.get("observed_at")), "observation_id": _txt(item.get("observation_id")),
            "issues": "; ".join(str(x) for x in (item.get("quality") or {}).get("issues", []))
                if isinstance(item.get("quality"), dict) else "",
        }
        offers.append(row)
        key = (row["product"].casefold(), row["source"].casefold(), row["seller_id"].casefold())
        if key not in latest or row["observed"] > latest[key]["observed"]: latest[key] = row
    return offers, list(latest.values())

def build_workbook(input_path, output_path):
    try:
        from openpyxl import Workbook
        from openpyxl.comments import Comment
        from openpyxl.formatting.rule import ColorScaleRule
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.worksheet.datavalidation import DataValidation
    except ImportError as exc:
        raise RuntimeError('Install optional dependency: pip install -e ".[reports]"') from exc
    query, observations = load_observations(input_path)
    offer_rows, rank_rows = collect_supplier_rows(observations)
    wb = Workbook()
    guide=wb.active; guide.title="راهنما"
    rank=wb.create_sheet("رتبه‌بندی فروشندگان")
    bulk_rank=wb.create_sheet("رتبه‌بندی فله")
    packaged_rank=wb.create_sheet("رتبه‌بندی بسته‌بندی")
    offers=wb.create_sheet("پیشنهادهای فروش")
    weights=wb.create_sheet("وزن‌ها")
    history=wb.create_sheet("تاریخچه قیمت و موجودی")
    navy, blue, pale = "17365D", "1F4E78", "D9EAF7"

    def setup(ws, widths):
        ws.sheet_view.rightToLeft=True; ws.sheet_view.showGridLines=False; ws.freeze_panes="A2"; ws.sheet_view.zoomScale=85
        for col,width in widths.items(): ws.column_dimensions[col].width=width
    def header(ws, labels):
        ws.append(labels); ws.row_dimensions[1].height=40
        for c in ws[1]:
            c.font=Font(name="Arial",bold=True,color="FFFFFF",size=10); c.fill=PatternFill("solid",fgColor=navy)
            c.alignment=Alignment(horizontal="center",vertical="center",wrap_text=True)
    def style(ws):
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font=Font(name="Arial",size=9); c.alignment=Alignment(vertical="top",wrap_text=True)
                c.border=Border(bottom=Side(style="hair",color="E7E6E6"))

    setup(guide,{"A":28,"B":105})
    guide.merge_cells("A1:B1"); guide["A1"]="گزارش ارزیابی و رتبه‌بندی فروشندگان MEVERD"
    guide["A1"].font=Font(name="Arial",size=14,bold=True,color="FFFFFF"); guide["A1"].fill=PatternFill("solid",fgColor=navy)
    guide["A1"].alignment=Alignment(horizontal="center",vertical="center")
    guide.append(["موضوع","توضیح"])
    for c in guide[2]: c.font=Font(name="Arial",bold=True,color="FFFFFF"); c.fill=PatternFill("solid",fgColor=blue)
    for row in [
        ["هدف","پیدا کردن بهترین فروشندگان هر محصول بر اساس شواهد واقعی پیشنهاد فروش؛ نه صرفاً ارزان‌ترین قیمت یا تخمین تقاضا."],
        ["ورودی",f"{Path(input_path).name} | عبارت جست‌وجو: {query or 'ثبت نشده'}"],
        ["مقیاس","۰ فاقد شواهد/نامطلوب، ۱ ضعیف، ۲ پایین، ۳ متوسط، ۴ خوب، ۵ بسیار خوب؛ بدون مدرک امتیاز ندهید."],
        ["قفل رتبه‌بندی","امتیاز و رتبه فقط پس از تکمیل هر پنج معیار و انتخاب وضعیت «تأییدشده» محاسبه می‌شود."],
        ["وزن‌ها","پیشنهاد قابل ویرایش: قیمت ۳۵٪، موجودی ۲۰٪، اعتبار ۲۰٪، حمل/شرایط ۱۵٪، شفافیت ۱۰٪؛ هنوز سیاست نهایی شرکت نیست."],
        ["هویت فروشنده","فروشنده‌ها فقط در محدوده همان منبع یکتا می‌شوند؛ نام مشابه بین منابع خودکار ادغام نمی‌شود."],
        ["تفکیک نوع عرضه","دو برگه مستقل برای فروشندگان فله و بسته‌بندی‌شده وجود دارد. نوع عرضه فقط با تصریح آگهی/منبع طبقه‌بندی می‌شود؛ موارد نامشخص فقط در فهرست کلی باقی می‌مانند."],
        ["رتبه برتر","برای نمایش ۱۰ فروشنده برتر، رتبه‌های ۱ تا ۱۰ را فیلتر کنید؛ اگر شواهد کافی نیست، تعداد کمتر می‌ماند."],
        ["محدودیت","آگهی، موجودی اعلامی یا امتیاز فروشگاه اثبات معامله، کیفیت فیزیکی یا ظرفیت پایدار نیست."],
        ["تاریخچه","این برگه فقط مشاهدات موجود در ورودی را نشان می‌دهد؛ روند زمانی نیازمند ورودی چند نوبت جمع‌آوری است."],
    ]: guide.append(row)
    style(guide)

    setup(weights,{"A":30,"B":16,"C":85}); header(weights,["معیار","وزن","روش ارزیابی"])
    desc=["قیمت فقط بین پیشنهادهای هم‌ارز همان کالا، ارز، واحد و تعداد بسته.",
          "موجودی/ظرفیت مستند؛ داده نامعلوم امتیاز مثبت نمی‌گیرد.",
          "سابقه و بازخورد معتبر؛ تعداد آگهی به‌تنهایی اعتبار نیست.",
          "هزینه و زمان ارسال، حداقل سفارش، پرداخت و مرجوعی.",
          "کامل بودن لینک منبع، زمان مشاهده و جزئیات قابل بررسی."]
    for name,w,d in zip(CRITERIA,WEIGHTS,desc): weights.append([name,w,d])
    weights.append(["جمع وزن‌ها","=SUM(B2:B6)","مجموع باید ۱۰۰٪ باشد."])
    style(weights)
    for r in range(2,7): weights.cell(r,2).number_format="0%"
    weights["B7"].number_format="0%"
    for c in weights[7]: c.fill=PatternFill("solid",fgColor=pale)

    setup(rank,{"A":24,"B":13,"C":22,"D":21,"E":18,"F":28,"G":35,"H":16,"I":17,"J":16,"K":19,"L":17,"M":17,"N":22,"O":24,"P":40,"Q":20})
    header(rank,["نام محصول","منبع","نام فروشنده","شناسه فروشنده در منبع","شهر فروشنده","شناسه مشاهده","لینک منبع",
      "امتیاز قیمت ۰-۵","امتیاز موجودی ۰-۵","امتیاز اعتبار ۰-۵","امتیاز حمل/شرایط ۰-۵","امتیاز شفافیت ۰-۵",
      "امتیاز نهایی /۱۰۰","رتبه در محصول و منبع","وضعیت راستی‌آزمایی","شکاف شواهد","نوع عرضه"])
    end=max(2,len(rank_rows)+1)
    for i,x in enumerate(rank_rows,start=2):
        rank.append([x["product"],x["source"],x["seller"],x["seller_id"],x["seller_city"],x["observation_id"],x["url"],
          None,None,None,None,None,None,None,"نیازمند راستی‌آزمایی",x["issues"],x["product_format"]])
        rank.cell(i,13, f'''=IF(OR(A{i}="",C{i}="",O{i}<>"تأییدشده",COUNT(H{i}:L{i})<>5),"",ROUND((H{i}*'وزن‌ها'!$B$2+I{i}*'وزن‌ها'!$B$3+J{i}*'وزن‌ها'!$B$4+K{i}*'وزن‌ها'!$B$5+L{i}*'وزن‌ها'!$B$6)/5*100,1))''')
        rank.cell(i,14, f'=IF(M{i}="","",1+COUNTIFS($A$2:$A{end},A{i},$B$2:$B{end},B{i},$Q$2:$Q{end},Q{i},$M$2:$M{end},">"&M{i}))')
    style(rank); rank.auto_filter.ref=f"A1:Q{max(1,len(rank_rows)+1)}"
    rank.conditional_formatting.add(f"M2:M{end}",ColorScaleRule(start_type="num",start_value=0,start_color="F8696B",mid_type="num",mid_value=60,mid_color="FFEB84",end_type="num",end_value=100,end_color="63BE7B"))
    dv=DataValidation(type="decimal",operator="between",formula1="0",formula2="5",allow_blank=True)
    rank.add_data_validation(dv); dv.add(f"H2:L{end}")
    status=DataValidation(type="list",formula1='"تأییدشده,نیازمند راستی‌آزمایی,ردشده,اطلاعات ناکافی"',allow_blank=True)
    rank.add_data_validation(status); status.add(f"O2:O{end}")
    rank["M1"].comment=Comment("بدون تکمیل هر پنج معیار و تأیید وضعیت، رتبه محاسبه نمی‌شود.","MEVERD")

    def add_rank_view(ws, selected_rows):
        setup(ws,{"A":24,"B":13,"C":22,"D":21,"E":18,"F":28,"G":35,"H":16,"I":17,"J":16,"K":19,"L":17,"M":17,"N":22,"O":24,"P":40,"Q":20})
        header(ws,["نام محصول","منبع","نام فروشنده","شناسه فروشنده در منبع","شهر فروشنده","شناسه مشاهده","لینک منبع",
          "امتیاز قیمت ۰-۵","امتیاز موجودی ۰-۵","امتیاز اعتبار ۰-۵","امتیاز حمل/شرایط ۰-۵","امتیاز شفافیت ۰-۵",
          "امتیاز نهایی /۱۰۰","رتبه در محصول و منبع","وضعیت راستی‌آزمایی","شکاف شواهد","نوع عرضه"])
        last=max(2,len(selected_rows)+1)
        for i,x in enumerate(selected_rows,start=2):
            ws.append([x["product"],x["source"],x["seller"],x["seller_id"],x["seller_city"],x["observation_id"],x["url"],
              None,None,None,None,None,None,None,"نیازمند راستی‌آزمایی",x["issues"],x["product_format"]])
            ws.cell(i,13,f'''=IF(OR(A{i}="",C{i}="",O{i}<>"تأییدشده",COUNT(H{i}:L{i})<>5),"",ROUND((H{i}*'وزن‌ها'!$B$2+I{i}*'وزن‌ها'!$B$3+J{i}*'وزن‌ها'!$B$4+K{i}*'وزن‌ها'!$B$5+L{i}*'وزن‌ها'!$B$6)/5*100,1))''')
            ws.cell(i,14,f'=IF(M{i}="","",1+COUNTIFS($A$2:$A{last},A{i},$B$2:$B{last},B{i},$Q$2:$Q{last},Q{i},$M$2:$M{last},">"&M{i}))')
        style(ws); ws.auto_filter.ref=f"A1:Q{max(1,len(selected_rows)+1)}"
        ws.conditional_formatting.add(f"M2:M{last}",ColorScaleRule(start_type="num",start_value=0,start_color="F8696B",mid_type="num",mid_value=60,mid_color="FFEB84",end_type="num",end_value=100,end_color="63BE7B"))
        scores=DataValidation(type="decimal",operator="between",formula1="0",formula2="5",allow_blank=True)
        ws.add_data_validation(scores); scores.add(f"H2:L{last}")
        verify=DataValidation(type="list",formula1='"تأییدشده,نیازمند راستی‌آزمایی,ردشده,اطلاعات ناکافی"',allow_blank=True)
        ws.add_data_validation(verify); verify.add(f"O2:O{last}")

    add_rank_view(bulk_rank,[x for x in rank_rows if x["product_format"]=="فله"])
    add_rank_view(packaged_rank,[x for x in rank_rows if x["product_format"]=="بسته‌بندی‌شده"])

    setup(offers,{"A":23,"B":22,"C":20,"D":18,"E":13,"F":17,"G":24,"H":34,"I":15,"J":24,"K":15,"L":24,"M":14,"N":17,"O":15,"P":15,"Q":16,"R":26,"S":17,"T":14,"U":18,"V":21,"W":28,"X":28,"Y":38,"Z":20})
    header(offers,["محصول","فروشنده","شناسه فروشنده","شهر فروشنده","منبع","نوع رکورد","شناسه پیشنهاد","لینک","قیمت خام","ارز / وضعیت ارز","نوع قیمت","واحد / وضعیت واحد","تعداد بسته","موجودی","هزینه ارسال","حداقل سفارش","زمان تحویل","شرایط پرداخت/مرجوعی","امتیاز خام فروشنده","تعداد بازخورد","قیمت غیرقابل اتکا؟","تعداد پیشنهاد اعلامی","زمان مشاهده","شناسه مشاهده","هشدار داده","نوع عرضه"])
    for x in offer_rows:
        offers.append([x["product"],x["seller"],x["seller_id"],x["seller_city"],x["source"],x["record_type"],x["record_id"],x["url"],x["amount"],x["currency"],x["price_kind"],x["unit"],x["package"],x["availability"],x["shipping"],x["minimum"],x["delivery"],x["terms"],x["rating"],x["reviews"],x["seller_price_unreliable"],x["reported_offer_count"],x["observed"],x["observation_id"],x["issues"],x["product_format"]])
    style(offers); offers.auto_filter.ref=f"A1:Z{max(1,len(offer_rows)+1)}"

    setup(history,{"A":23,"B":22,"C":20,"D":13,"E":15,"F":12,"G":17,"H":21,"I":28,"J":34,"K":38,"L":20})
    header(history,["محصول","فروشنده","شناسه فروشنده","منبع","قیمت خام","ارز","موجودی","زمان مشاهده","شناسه مشاهده","لینک منبع","هشدار","نوع عرضه"])
    for x in sorted(offer_rows,key=lambda v:(v["product"],v["source"],v["seller_id"],v["observed"])):
        history.append([x["product"],x["seller"],x["seller_id"],x["source"],x["amount"],x["currency"],x["availability"],x["observed"],x["observation_id"],x["url"],x["issues"],x["product_format"]])
    style(history); history.auto_filter.ref=f"A1:L{max(1,len(offer_rows)+1)}"
    for ws in wb.worksheets:
        ws.sheet_properties.pageSetUpPr.fitToPage=True; ws.page_setup.fitToWidth=1; ws.page_setup.fitToHeight=0; ws.page_setup.orientation="landscape"
    out=Path(output_path); out.parent.mkdir(parents=True,exist_ok=True); wb.save(out)
    return {"observations":len(observations),"seller_offers":len(offer_rows),"rankable_seller_rows":len(rank_rows),
            "bulk_supplier_rows":sum(x["product_format"]=="فله" for x in rank_rows),
            "packaged_supplier_rows":sum(x["product_format"]=="بسته‌بندی‌شده" for x in rank_rows),
            "unknown_format_supplier_rows":sum(x["product_format"]=="نامشخص" for x in rank_rows)}

def main(argv=None):
    p=argparse.ArgumentParser(description="Export MEVERD supplier report to Persian Excel.")
    p.add_argument("--input",required=True); p.add_argument("--output",default="supplier-ranking-report.xlsx")
    a=p.parse_args(argv)
    print(json.dumps({"output":a.output,**build_workbook(a.input,a.output)},ensure_ascii=False,indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
