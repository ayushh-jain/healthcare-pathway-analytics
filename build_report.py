"""Compile a self-contained Power BI template from the provider-month CSV."""

import argparse
import base64
import csv
import json
import subprocess
import tempfile
import uuid
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "HealthcarePathways.pbit"
NAVY = "#102F47"
TEAL = "#007970"
BLUE = "#495DB3"
WHITE = "#FFFFFF"
FIELDS = ["waiting", "within18", "over18", "over52"]


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "rtt/southampton/" + key))


def save(folder, file, obj):
    folder.mkdir(exist_ok=True, parents=True)
    (folder / file).write_text(
        json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def inputs():
    with (ROOT / "provider_month.csv").open(encoding="utf-8") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: (r["month"], r["provider_code"]))
    names = {r["provider_code"]: r["provider"] for r in rows}
    months = sorted({r["month"] for r in rows})
    return {
        "Pathways": [
            [r["month"], r["provider_code"], *[int(r[k]) for k in FIELDS]] for r in rows
        ],
        "Providers": [[k, v] for k, v in sorted(names.items())],
        "Periods": [[m, int(m.replace("-", ""))] for m in months],
    }


def table(name, fields, rows):
    # Power Query supports inline rows via a compressed JSON array.
    data = json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode()
    payload = base64.b64encode(zlib.compress(data, 9)[2:-4]).decode()
    columns = []
    types = []
    for col, kind in fields:
        columns.append(
            dict(
                name=col,
                dataType=kind,
                sourceColumn=col,
                summarizeBy="none",
                isHidden=name == "Pathways" or col == "MonthKey",
            )
        )
        types.append(
            '{"'
            + col
            + '", '
            + ("type text" if kind == "string" else "Int64.Type")
            + "}"
        )
    labels = ", ".join('"' + c + '"' for c, t in fields)
    expression = [
        "let",
        f'    Rows = Json.Document(Binary.Decompress(Binary.FromText("{payload}", BinaryEncoding.Base64), Compression.Deflate)),',
        "    Source = Table.FromRows(Rows, {" + labels + "}),",
        "    Typed = Table.TransformColumnTypes(Source, {"
        + ", ".join(types)
        + '}, "en-GB")',
        "in",
        "    Typed",
    ]
    return dict(
        name=name,
        columns=columns,
        partitions=[
            dict(name=name, mode="import", source=dict(type="m", expression=expression))
        ],
    )


def database():
    data = inputs()
    fact = table(
        "Pathways",
        [("Period", "string"), ("Code", "string")]
        + [(k + "Count", "int64") for k in FIELDS],
        data["Pathways"],
    )
    providers = table(
        "Providers", [("Code", "string"), ("Provider", "string")], data["Providers"]
    )
    periods = table(
        "Periods", [("Period", "string"), ("MonthKey", "int64")], data["Periods"]
    )
    measures = []

    def add(name, dax, fmt="#,0"):
        measures.append(dict(name=name, expression=dax, formatString=fmt))

    for field, title in zip(FIELDS, ["Waiting", "Within 18", "Over 18", "Over 52"]):
        add(
            title,
            f"VAR k = MAX('Periods'[MonthKey]) RETURN CALCULATE(SUM('Pathways'[{field}Count]), 'Periods'[MonthKey] = k)",
        )
    for name in ("Within 18", "Over 52"):
        add(name + " %", f"DIVIDE([{name}], [Waiting])", "0.00%")
        add(
            "All " + name + " %",
            f"CALCULATE([{name} %], REMOVEFILTERS('Providers'))",
            "0.00%",
        )
    for name in ("Waiting", "Over 18", "Over 52", "Within 18 %", "Over 52 %"):
        add(
            "RHM " + name,
            f"""CALCULATE([{name}], FILTER(ALL('Providers'), 'Providers'[Code] = "RHM"))""",
            "0.00%" if "%" in name else "#,0",
        )
    add(
        "Gap 18 pp",
        "IF(NOT ISBLANK([Within 18 %]), 100 * ([Within 18 %] - [All Within 18 %]))",
        "+0.00;-0.00;0.00",
    )
    add(
        "RHM gap pp",
        "100 * ([RHM Within 18 %] - [All Within 18 %])",
        "+0.00;-0.00;0.00",
    )
    measures.append(dict(name="Snapshot", expression="MAX('Periods'[Period])"))
    fact["measures"] = measures
    links = [
        dict(
            name=uid(key),
            fromTable="Pathways",
            fromColumn=key,
            toTable=dim,
            toColumn=key,
            crossFilteringBehavior="oneDirection",
        )
        for dim, key in [("Providers", "Code"), ("Periods", "Period")]
    ]
    return dict(
        name=uid("database"),
        compatibilityLevel=1565,
        model=dict(
            culture="en-GB",
            defaultPowerBIDataSourceVersion="powerBI_V3",
            sourceQueryCulture="en-GB",
            tables=[fact, providers, periods],
            relationships=links,
            annotations=[dict(name="__PBI_TimeIntelligenceEnabled", value="0")],
        ),
    )


def lit(value):
    if isinstance(value, bool):
        v = str(value).lower()
    elif isinstance(value, int):
        v = str(value) + "D"
    else:
        v = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": v}}}


def color(hexcode):
    return {"solid": {"color": lit(hexcode)}}


def props(**kw):
    return [{"properties": kw}]


def query(roles, order=None):
    sources = {"Pathways": "f", "Periods": "m", "Providers": "p"}
    select = []
    used = {}
    expressions = {}
    projections = {}
    for role, fields in roles.items():
        projections[role] = []
        for field in fields:
            entity = (
                "Periods"
                if field == "Period"
                else "Providers" if field in ("Code", "Provider") else "Pathways"
            )
            used[entity] = sources[entity]
            ref = entity + "." + field
            expr = {
                "Measure" if entity == "Pathways" else "Column": {
                    "Expression": {"SourceRef": {"Source": used[entity]}},
                    "Property": field,
                }
            }
            expressions[field] = expr
            select.append(dict(**expr, Name=ref, NativeReferenceName=field))
            item = dict(queryRef=ref)
            if role == "Category" or (entity != "Pathways" and len(fields) == 1):
                item["active"] = True
            projections[role].append(item)
    q = dict(
        Version=2,
        From=[dict(Name=v, Entity=k, Type=0) for k, v in used.items()],
        Select=select,
    )
    if order:
        q["OrderBy"] = [dict(Direction=order[1], Expression=expressions[order[0]])]
    return dict(projections=projections, prototypeQuery=q)


class Page:
    def __init__(self, root, index, title, heading, caption):
        self.path = root / "sections" / str(index)
        self.index = index
        self.n = 0
        save(
            self.path,
            "section.json",
            dict(
                name="ReportSection" + uid(title).replace("-", "")[:20],
                displayName=title,
                ordinal=index,
                width=1280,
                height=760,
                displayOption=1,
            ),
        )
        save(self.path, "filters.json", [])
        save(
            self.path,
            "config.json",
            dict(
                objects=dict(
                    background=props(color=color("#EEF4F6"), transparency=lit(0))
                )
            ),
        )
        self.text(20, 14, 1240, 82, heading, caption)

    def visual(
        self, kind, x, y, w, h, title="", roles=None, order=None, objects=None, bg=WHITE
    ):
        self.n += 1
        path = self.path / "visualContainers" / f"{self.n:03}"
        pos = dict(x=x, y=y, z=1000 * self.n, width=w, height=h, tabOrder=self.n * 1000)
        vc = dict(
            background=props(show=lit(True), color=color(bg), transparency=lit(0))
        )
        if title:
            vc["title"] = props(
                show=lit(True),
                text=lit(title),
                fontColor=color(NAVY),
                fontSize=lit(12),
                alignment=lit("center"),
            )
        visual = dict(
            visualType=kind,
            drillFilterOtherVisuals=True,
            objects=objects or {},
            vcObjects=vc,
        )
        if roles:
            visual.update(query(roles, order))
        save(path, "visualContainer.json", pos)
        save(
            path,
            "config.json",
            dict(
                name=uid(f"page{self.index}visual{self.n}").replace("-", "")[:20],
                layouts=[dict(id=0, position=pos)],
                singleVisual=visual,
            ),
        )
        save(path, "filters.json", [])

    def text(self, x, y, w, h, heading, caption):
        paragraphs = [
            dict(
                textRuns=[
                    dict(
                        value=line,
                        textStyle=dict(fontSize=size, color=ink, fontFamily="Segoe UI"),
                    )
                ]
            )
            for line, size, ink in [
                (heading, "19pt", WHITE),
                (caption, "11pt", "#C6EAE8"),
            ]
        ]
        self.visual(
            "textbox",
            x,
            y,
            w,
            h,
            objects=dict(general=props(paragraphs=paragraphs)),
            bg=NAVY,
        )

    def cards(self, y, fields):
        for i, (label, field) in enumerate(fields):
            self.visual(
                "card",
                20 + 313 * i,
                y,
                301,
                100,
                label,
                dict(Values=[field]),
                objects=dict(
                    labels=props(
                        fontSize=lit(24), color=color(TEAL), labelDisplayUnits=lit(1)
                    ),
                    categoryLabels=props(show=lit(False)),
                ),
            )

    def trend(self, x, label, measures):
        series = [
            dict(
                properties=dict(fill=color(ink)),
                selector=dict(metadata="Pathways." + field),
            )
            for field, ink in zip(measures, [TEAL, BLUE])
        ]
        self.visual(
            "lineChart",
            x,
            220,
            614,
            276,
            label,
            dict(Category=["Period"], Y=measures),
            ("Period", 1),
            dict(
                dataPoint=series,
                legend=props(show=lit(True), position=lit("Top")),
                categoryAxis=props(showAxisTitle=lit(False)),
                valueAxis=props(showAxisTitle=lit(False)),
                lineStyles=props(showMarker=lit(True)),
            ),
        )

    def grid(self, y, h, label, fields, order):
        self.visual(
            "tableEx",
            20,
            y,
            1240,
            h,
            label,
            dict(Values=fields),
            order,
            dict(
                total=props(totals=lit(False)),
                columnHeaders=props(
                    fontColor=color(WHITE), backColor=color(NAVY), fontSize=lit(10)
                ),
                values=props(fontSize=lit(10)),
                grid=props(rowPadding=lit(2)),
            ),
        )

    def slicer(self, x, w, field):
        self.visual(
            "slicer",
            x,
            106,
            w,
            80,
            roles=dict(Values=[field]),
            objects=dict(
                data=props(mode=lit("Dropdown")),
                general=props(selfFilterEnabled=lit(True)),
                selection=props(singleSelect=lit(False)),
            ),
        )


def project(root):
    save(
        root,
        ".pbixproj.json",
        dict(version="0.10", settings=dict(model=dict(serializationMode="Raw"))),
    )
    (root / "Version.txt").write_text("1.28")
    save(
        root,
        "ReportMetadata.json",
        dict(Version=5, AutoCreatedRelationships=[], CreatedFrom="Desktop"),
    )
    save(
        root,
        "ReportSettings.json",
        dict(
            Version=1,
            ReportSettings=dict(IsRelationshipAutodetectionEnabled=False),
            QueriesSettings=dict(
                TypeDetectionEnabled=True, RelationshipImportEnabled=False
            ),
        ),
    )
    save(root / "Model", "database.json", database())
    report = root / "Report"
    save(
        report,
        "report.json",
        dict(
            id=0,
            layoutOptimization=0,
            resourcePackages=[],
            pods=[],
            publicCustomVisuals=[],
        ),
    )
    save(
        report,
        "config.json",
        dict(
            version="5.59",
            activeSectionIndex=0,
            defaultDrillFilterOtherVisuals=True,
            settings=dict(
                useStylableVisualContainerHeader=True, useNewFilterPaneExperience=True
            ),
        ),
    )
    save(report, "filters.json", [])
    page = Page(
        report,
        0,
        "Southampton",
        "University Hospital Southampton   /   Elective waiting times",
        "April 2025 to January 2026    •    Cards show the latest selected month    •    All providers includes Southampton (RHM), weighted by pathways",
    )
    page.cards(
        108,
        [
            ("RHM waiting", "RHM Waiting"),
            ("Within 18 weeks", "RHM Within 18 %"),
            ("Gap vs all providers (pp)", "RHM gap pp"),
            ("Over 52 weeks", "RHM Over 52"),
        ],
    )
    page.trend(
        20,
        "Within 18 weeks   /   Higher is better",
        ["RHM Within 18 %", "All Within 18 %"],
    )
    page.trend(
        646, "Over 52 weeks   /   Lower is better", ["RHM Over 52 %", "All Over 52 %"]
    )
    page.grid(
        508,
        238,
        "Monthly comparison   •   Gap in percentage points for the 18-week measure",
        [
            "Period",
            "RHM Waiting",
            "RHM Over 18",
            "RHM Within 18 %",
            "All Within 18 %",
            "RHM gap pp",
            "RHM Over 52",
            "RHM Over 52 %",
            "All Over 52 %",
        ],
        ("Period", 1),
    )
    page = Page(
        report,
        1,
        "Provider review",
        "Provider review   /   Where is the largest backlog?",
        "Select a period and provider. Multiple periods use the latest month. Gap compares the selected provider rate with all reporting providers.",
    )
    page.slicer(20, 307, "Period")
    page.slicer(339, 921, "Provider")
    page.cards(
        198,
        [
            ("Snapshot", "Snapshot"),
            ("Waiting pathways", "Waiting"),
            ("Within 18 weeks", "Within 18 %"),
            ("Over 52 weeks", "Over 52"),
        ],
    )
    page.grid(
        310,
        436,
        "Workload by provider   •   Sorted by pathways over 18 weeks",
        [
            "Code",
            "Provider",
            "Waiting",
            "Over 18",
            "Within 18 %",
            "Gap 18 pp",
            "Over 52",
            "Over 52 %",
        ],
        ("Over 18", 2),
    )


def validate(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        model = json.loads(
            z.read("DataModelSchema").decode("utf-16-le").lstrip("\ufeff")
        )["model"]
        pages = json.loads(
            z.read("Report/Layout").decode("utf-16-le").lstrip("\ufeff")
        )["sections"]
    expected = inputs()
    fields = set()
    assert len(model["tables"]) == 3 and len(model["relationships"]) == 2
    for t in model["tables"]:
        expr = t["partitions"][0]["source"]["expression"]
        m_code = " ".join(expr) if isinstance(expr, list) else expr
        data = m_code.split('Binary.FromText("')[1].split('"')[0]
        assert (
            json.loads(zlib.decompress(base64.b64decode(data), -15))
            == expected[t["name"]]
        )
        fields.update(
            t["name"] + "." + v["name"] for v in t["columns"] + t.get("measures", [])
        )
    assert sorted(len(s["visualContainers"]) for s in pages) == [8, 8]
    for page in pages:
        for v in page["visualContainers"]:
            assert (
                v["x"] + v["width"] <= page["width"]
                and v["y"] + v["height"] <= page["height"]
            )
            visual = json.loads(v["config"])["singleVisual"]
            if visual["visualType"] != "textbox":
                refs = {
                    r["queryRef"]
                    for group in visual["projections"].values()
                    for r in group
                }
                assert (
                    refs == {s["Name"] for s in visual["prototypeQuery"]["Select"]}
                    and refs <= fields
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--compiler", default="pbi-tools.core")
    args = p.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        project(Path(folder))
        subprocess.run(
            [args.compiler, "compile", Path(folder).name, REPORT.name, "PBIT", "true"],
            check=True,
            cwd=ROOT,
        )
    validate(REPORT)
    print("Validated embedded rows, visual bindings and page bounds.")
