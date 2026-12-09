import frappe

def tayyorla():
    for n in frappe.get_all("Davomat Sabab", pluck="name"):
        frappe.delete_doc("Davomat Sabab", n, ignore_permissions=True, force=True)
    def s(xodim, sana, sabab, tush=None):
        if not frappe.db.exists("Employee", xodim):
            print("YO'Q:", xodim); return
        d = frappe.new_doc("Davomat Sabab")
        d.xodim, d.sana, d.sabab, d.tushuntirish = xodim, sana, sabab, tush
        d.flags.ignore_permissions = True
        d.insert()
    s("HR-EMP-00188", "2026-12-01", "Kasal")
    s("HR-EMP-00188", "2026-12-02", "Ruxsat olgan")
    s("HR-EMP-00188", "2026-12-03", "Sababsiz", "Yozmagan")
    s("HR-EMP-00188", "2026-12-04", "Sababsiz", "Yozgan")   # kelmagan + yozgan
    s("HR-EMP-00188", "2026-12-05", "Sababsiz", "Yozgan")   # erta ketgan + yozgan
    s("HR-EMP-00173", "2026-12-08", "Xizmatda")
    s("HR-EMP-00174", "2026-12-02", "Ruxsat olgan")
    frappe.db.commit()
    from target_zenit.integrations.moodle_sabab import push_kun
    for sana in ["2026-12-01","2026-12-02","2026-12-03","2026-12-04","2026-12-05","2026-12-08"]:
        print(sana, "->", push_kun(sana))
