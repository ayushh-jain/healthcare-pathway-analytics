"""Rebuild aggregated NHS RTT provider metrics from revised source archives."""
from pathlib import Path
import argparse, hashlib, json, sqlite3, urllib.request, zipfile
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from dashboard_builder import build_dashboard

ROOT=Path(__file__).resolve().parent
SOURCES={m:f"https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2025/07/Full-CSV-data-file-{m}-ZIP-4M-revised.zip" for m in ("Jan25","Feb25","Mar25")}
MONTHS=dict(Jan25="2025-01",Feb25="2025-02",Mar25="2025-03")
BUCKETS=[f"Gt {i:02} To {i+1:02} Weeks SUM 1" for i in range(104)]+["Gt 104 Weeks SUM 1"]
KEYS=["Provider Org Code","Provider Org Name","Commissioner Org Code","RTT Part Type","Treatment Function Code","Total All"]
def read_month(path,month):
    with zipfile.ZipFile(path) as z:
        csv=next(n for n in z.namelist() if n.endswith(".csv"))
        with z.open(csv) as f:
            raw=pd.read_csv(f,usecols=KEYS+BUCKETS,encoding="latin1",low_memory=False)
    x=raw[(raw["RTT Part Type"]=="Part_2") & (raw["Treatment Function Code"]=="C_999")].copy()
    assert not x.duplicated(["Provider Org Code","Commissioner Org Code"]).any()
    assert not x[["Provider Org Code","Commissioner Org Code"]].isna().any().any()
    b=x[BUCKETS].apply(pd.to_numeric,errors="raise").fillna(0)
    assert (b>=0).all().all() and (b%1==0).all().all()
    assert b.sum(axis=1).eq(x["Total All"]).all()
    f=pd.DataFrame({"month":month,"provider_code":x["Provider Org Code"],"provider":x["Provider Org Name"],"waiting":b.sum(axis=1),"within18":b.iloc[:,:18].sum(axis=1),"over18":b.iloc[:,18:].sum(axis=1),"over52":b.iloc[:,52:].sum(axis=1)})
    out=f.groupby(["month","provider_code","provider"],dropna=False,as_index=False).sum(numeric_only=True)
    assert not out.duplicated(["month","provider_code"]).any()
    return out,{"raw_rows":len(raw),"selected_rows":len(x),"waiting":int(out.waiting.sum()),"sha256":hashlib.sha256(Path(path).read_bytes()).hexdigest()}
def main(raw_dir):
    raw_dir.mkdir(exist_ok=True,parents=True)
    tables=[]; audit=[]
    for m,url in SOURCES.items():
        path=raw_dir/f"{m}.zip"
        if not path.exists(): urllib.request.urlretrieve(url,path)
        t,a=read_month(path,MONTHS[m]);tables.append(t);audit.append({"period":MONTHS[m],"url":url,**a})
    df=pd.concat(tables,ignore_index=True)
    df["within18_pct"]=100*df.within18/df.waiting
    df["over52_pct"]=100*df.over52/df.waiting
    assert df.waiting.eq(df.within18+df.over18).all() and (df.over52<=df.over18).all()
    df.to_csv(ROOT/"provider_month.csv",index=False)
    monthly=df.groupby("month",as_index=False)[["waiting","within18","over18","over52"]].sum()
    monthly["within18_pct"]=100*monthly.within18/monthly.waiting
    monthly.to_csv(ROOT/"monthly_summary.csv",index=False)
    (ROOT/"source_manifest.json").write_text(json.dumps(audit,indent=2))
    with sqlite3.connect(ROOT/"analytics.sqlite") as c:
        df.to_sql("provider_month",c,if_exists="replace",index=False)
        c.execute("create unique index if not exists provider_period on provider_month(month,provider_code)")
    latest=df[df.month==monthly.month.max()].nlargest(10,"over18").sort_values("over18")
    fig,ax=plt.subplots(1,2,figsize=(13,5.8),layout="constrained")
    fig.suptitle("NHS England | Elective waiting-list pressure",fontsize=17,fontweight="bold")
    ax[0].plot(monthly.month,monthly.waiting/1e6,"o-",c="#007b75",lw=3); ax[0].set_ylabel("Incomplete pathways (millions)"); ax[0].set_title("Reported provider total"); ax[0].grid(alpha=.2)
    ax[1].barh(latest.provider_code,latest.over18/1000,color="#1d607d"); ax[1].set_xlabel("Pathways waiting >18 weeks (thousands)"); ax[1].set_title("March 2025 | ten largest overdue counts")
    fig.savefig(ROOT/"overview.png",dpi=150);plt.close(fig)
    fields=[{"key":k,"label":l,**({"format":"pct"} if k.endswith("_pct") else {})} for k,l in [("provider_code","Code"),("provider","Provider"),("waiting","Waiting"),("within18_pct","Within 18 weeks"),("over18","Over 18 weeks"),("over52","Over 52 weeks"),("over52_pct","Over 52 weeks %")]]
    build_dashboard(ROOT/"dashboard.html",title="Elective pathway performance",subtitle="NHS England revised aggregate RTT data · January–March 2025 · incomplete pathways, not unique people",data=df.round(3).to_dict("records"),filter_field="month",label_field="provider",value_field="over18",value_label="Over-18-week pathway count",cards=[{"label":"Waiting pathways","key":"waiting"},{"label":"Within 18 weeks","key":"within18","den":"waiting","mode":"ratio","format":"pct"},{"label":"Over 52 weeks","key":"over52"},{"label":"Providers displayed","mode":"count","key":"waiting"}],fields=fields)
    print(monthly.to_string(index=False)); print(latest[["provider_code","provider","over18"]].tail(3).to_string(index=False))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--raw-dir",type=Path,default=ROOT/"raw");main(p.parse_args().raw_dir)
