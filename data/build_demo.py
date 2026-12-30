"""Generate fictional scheme records and their corresponding demo guidelines."""
import json
from pathlib import Path

def rule(id, label, field, op, value, clause, category, kind="text", evidence=None):
    return dict(id=id,label=label,field=field,operator=op,value=value,clause=clause,category=category,kind=kind,evidence=evidence)

def scheme(id,name,level,agency,objective,tags,works,prohibited,beneficiaries,ceiling,share,timeline,docs,survey,convergence):
    rules=[
      rule("work","Proposed work/activity","work","in",works,"2.1","Eligibility","select"),
      rule("location","Project location","location","in",["Rural Village Panchayat"],"2.2","Eligibility","select"),
      rule("beneficiary","Beneficiary / asset owner","beneficiary","in",beneficiaries,"2.3","Eligibility","select"),
      rule("components","Does the proposal include any prohibited expenditure?","components","none_of",prohibited,"3.2","Compliance","multi"),
      rule("funding","Requested amount from this scheme (INR)","requested_funding","lte",ceiling,"4.1","Financial","number"),
      rule("contribution","Other verified project contribution (INR)","other_contribution","nonnegative",0,"4.2","Financial","number"),
      rule("cost","Eligible project cost (INR)","eligible_cost","positive",0,"4.2","Financial","number"),
      rule("approval","Technical approval obtained?","technical_approval","eq",True,"5.1","Approvals","boolean","Technical approval letter"),
    ]
    for i,doc in enumerate(docs,1):
        rules.append(rule(f"doc{i}",f"Available: {doc}",f"document_{i}","eq",True,f"5.2.{i}","Documents","boolean",doc))
    clauses=[
     {"id":"2.1","text":"Eligible work: "+", ".join(works)+"."},
     {"id":"2.2","text":"Demo projects must be in a rural Village Panchayat."},
     {"id":"2.3","text":"Eligible beneficiaries / asset owners: "+", ".join(beneficiaries)+"."},
     {"id":"3.1","text":"Permissible components are limited to: "+", ".join(works)+"."},
     {"id":"3.2","text":"Prohibited expenditure: "+", ".join(prohibited)+"."},
     {"id":"4.1","text":f"Maximum scheme contribution per project: INR {ceiling:,}."},
     {"id":"4.2","text":f"Scheme contribution must not exceed {share}% of eligible project cost; other sources must cover the remaining cost without duplicate claims."},
     {"id":"5.1","text":"A technical approval letter is required before application."},
     *[{"id":f"5.2.{i}","text":f"Submit {doc} with the application."} for i,doc in enumerate(docs,1)],
     {"id":"6.1","text":"Collect baseline information: "+", ".join(survey)+"."},
     {"id":"6.2","text":f"Prepare concept note, conduct survey and prepare DPR; obtain approvals from {agency}; submit application and wait for sanction before work begins."},
     {"id":"7.1","text":"Demo convergence is permitted only with these listed schemes for distinct expenditure: "+(", ".join(convergence) or "None")+"."},
    ]
    return dict(id=id,name=name,government_level=level,agency=agency,summary=objective,tags=tags,work_types=works,prohibited=prohibited,beneficiaries=beneficiaries,locations=["Rural Village Panchayat"],ceiling=ceiling,share_percent=share,timeline=timeline,convergence=convergence,documents=docs,survey=survey,portal="Demo only — no live application portal",guideline_title=f"Illustrative {id} Guidelines",source_url="",source_type="demo",effective_date="2026-01-01",clauses=clauses,rules=rules,
      pathway=[
       dict(stage="Concept",action="Define objective, site and eligible work.",document="Concept note",format="PDF",authority="Village Panchayat",clause="6.2"),
       dict(stage="Survey",action="Collect baseline information and verify existing assets.",document="Baseline survey",format="Spreadsheet / PDF",authority="Block technical team (illustrative)",clause="6.1"),
       dict(stage="DPR",action="Prepare technical design, schedule, and cost estimate.",document="Detailed Project Report",format="PDF + cost spreadsheet",authority="Block technical team (illustrative)",clause="6.2"),
       dict(stage="Approvals",action="Obtain formal technical approval and evidence.",document="Approval letter",format="PDF",authority=agency,clause="5.1"),
       dict(stage="Application",action="Submit required documents using the prescribed application route.",document="Application + "+", ".join(docs),format="PDF",authority=agency,clause="6.2"),
       dict(stage="Funding",action="Confirm sanction and distinct funding allocations before work.",document="Funding sanction",format="PDF",authority=agency,clause="4.2"),
       dict(stage="Implementation",action="Execute only approved activities and retain records.",document="Work completion report",format="PDF",authority="Village Panchayat",clause="3.1")
      ])

schemes=[
scheme("DEMO-01","Rural Public Building Solarisation","Union Government","Illustrative Energy Department","Rooftop solar and renewable electricity for rural government public buildings",["solar","solarise","solarize","rooftop","renewable","electricity","government buildings","energy","சூரிய"],["Rooftop solar installation","Solar inverter installation"],["Land purchase","Private household installation"],["Government / Panchayat"],1000000,70,"4–6 months (sample)",["Building ownership record","Energy survey","Cost estimate"],["Building inventory","Roof area (m²)","Monthly electricity consumption (kWh)","Existing solar capacity (kW)","Estimated cost (INR)"],["DEMO-02"]),
scheme("DEMO-02","Panchayat Green Infrastructure Fund","State Government","Illustrative Rural Development Department","Energy efficient rural public buildings and complementary green infrastructure",["solar","energy","government buildings","green","efficiency","lighting","public buildings"],["Energy-efficient lighting","Electrical safety upgrades","Rooftop solar installation"],["Land purchase","Private commercial construction"],["Government / Panchayat"],500000,50,"3–5 months (sample)",["Building inventory","Technical estimate"],["Building inventory","Existing electrical condition","Energy demand","Estimated cost (INR)"],["DEMO-01"]),
scheme("DEMO-03","Rural Drinking Water Improvement Mission","Mission","Illustrative Water Mission","Improve rural piped drinking water, tanks and village supply",["water","drinking","tank","pipeline","supply","குடிநீர்"],["Water pipeline","Public water tank rehabilitation"],["Industrial water supply","Land purchase"],["Government / Panchayat","Village water committee"],1500000,80,"6–9 months (sample)",["Water quality report","Site ownership record","Cost estimate"],["Household coverage","Water source","Water quality","Supply capacity","Estimated cost (INR)"],["DEMO-04"]),
scheme("DEMO-04","Village Water Conservation Grant","Board","Illustrative Water Resources Board","Restore ponds, rainwater harvesting and recharge structures",["pond","rainwater","water","conservation","recharge","tank","lake","குளம்"],["Pond restoration","Rainwater harvesting","Recharge structure"],["Private commercial development","Land purchase"],["Government / Panchayat"],800000,60,"4–7 months (sample)",["Site map","Survey report","Cost estimate"],["Waterbody inventory","Catchment area","Storage capacity","Estimated cost (INR)"],["DEMO-03"]),
scheme("DEMO-05","Rural Connectivity Improvement","Agency","Illustrative Rural Roads Agency","Upgrade village roads and related public access improvements",["roads","road","connectivity","street","pavement","transport","சாலை"],["Village road repair","Pedestrian access"],["Private driveway","Land purchase"],["Government / Panchayat"],2000000,75,"6–12 months (sample)",["Road condition survey","Cost estimate"],["Road inventory","Length (km)","Surface condition","Estimated cost (INR)"],[]),
scheme("DEMO-06","Community Waste Management Support","Special-purpose fund","Illustrative Sanitation Fund","Village waste segregation, collection and community composting infrastructure",["waste","garbage","compost","sanitation","recycling","segregation","குப்பை"],["Waste segregation centre","Community composting","Collection equipment"],["Private commercial waste plant","Land purchase"],["Government / Panchayat","Community organisation"],600000,65,"3–6 months (sample)",["Waste generation survey","Site plan","Cost estimate"],["Daily waste volume","Collection coverage","Existing facilities","Estimated cost (INR)"],[])
]
Path(__file__).with_name("demo_schemes.json").write_text(json.dumps(schemes,ensure_ascii=False,indent=2)+"\n")
