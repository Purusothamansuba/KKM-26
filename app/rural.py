"""Reviewed, deliberately scoped Tamil Nadu rural-project mappings.

These are deterministic screens. Selection, local availability and documentary
evidence still require the implementing authority. Never reuse a changed digest.
"""
from .namakku import STAGES

HOUSING="MORD-PMAYG"
ROAD="MORD-PMGSY4"
WATER="DDWS-JJM2"
SOURCES={
 HOUSING:dict(name="PMAY-G · one rural household in Tamil Nadu",
  url="https://pmayg.dord.gov.in/netiay/writereaddata/Circulars/Letter%20to%20all%20States%2014%20Aug%20%281%29.pdf",
  sha256="af4b56394e80a4469093614024545cb884bf120da01d6a4884cb8ebeb215a721",
  issuer="Ministry of Rural Development", starts="2024-08-14",expires="2029-03-31",
  directory="https://pmayg.dord.gov.in/netiayHome/home.aspx"),
 ROAD:dict(name="PMGSY-IV · new connectivity in Tamil Nadu plains",
  url="https://cdnbbsr.s3waas.gov.in/s3d9ff90f4000eacd3a6c9cb27f78994cf/uploads/2025/04/202504171296783958.pdf",
  sha256="43f2d3838c526b12d9f5dbebfa19bc3b73eb0242da659f139ee5c3faa74dbd7a",
  issuer="Ministry of Rural Development / NRIDA",starts="2024-04-01",expires="2029-03-31",
  directory="https://pmgsy.nic.in/"),
 WATER:dict(name="Jal Jeevan Mission 2.0 · approved ongoing rural schemes",
  url="https://jaljeevanmission.gov.in/sites/default/files/guideline/Operational-Guidelines-JJM-2.pdf",
  sha256="191d39118d7cb62e4fe7a1948b70404b4c2644bf7308bc882f40fec6f01cdabb",
  issuer="Department of Drinking Water and Sanitation",starts="2026-05-22",expires="2028-12-31",
  directory="https://jaljeevanmission.gov.in/guidelines"),
}
def build(key):
    source=SOURCES[key]
    clauses={}
    rules=[]
    def cite(ref,page,text):
        clauses[ref]=dict(id=ref,page=page,text=text,url=source["url"]+f"#page={page}")
    def rule(field,label,ref,op="eq",value=True,group="Eligibility",evidence=None,planning=False,whole=False):
        rules.append(dict(id=field,field=field,label=label,clause=ref,operator=op,value=value,
            category=group,evidence=evidence,planning=planning,whole=whole,
            kind={"eq":"boolean","in":"select","none_of":"multi"}.get(op,"number")))
    location=["Rural Village Panchayat"]
    owner=["Private individual"] if key==HOUSING else ["Government / Panchayat"]
    limit=None
    share=None
    if key==HOUSING:
        cite("I",1,"The revised phase continues through FY 2028–29. Selection uses the updated eligible household lists.")
        cite("II",1,"The revised ten automatic exclusions apply to additional potential beneficiaries.")
        cite("II.iii",1,"A Kisan Credit Card limit of ₹50,000 or above excludes the household.")
        cite("II.vi",1,"Any family member earning more than ₹15,000 per month excludes the household.")
        cite("II.ix",1,"Ownership of at least 2.5 acres of irrigated land excludes the household.")
        cite("II.x",1,"Ownership of at least five acres of unirrigated land excludes the household.")
        cite("III",1,"First-time beneficiary households receive priority in this phase.")
        cite("IV",1,"Plain-area unit assistance is ₹1.20 lakh. This screen covers one household, excluding state additions.")
        works={"New rural house for one eligible household":["rural housing","new rural house","new house","houseless","pmay-g","pmay g","build houses","construct houses"]}
        summary="One-household screening under the 14 August 2024 revision. Confirm housing deprivation, list verification, selection and local allocation separately. Multi-household estimates need separate proposals."
        funding="Up to ₹1,20,000 per eligible household in Tamil Nadu plains. State additions and convergence are excluded from this estimate."
        prohibited=["Motorised three/four-wheeler","Mechanised three/four-wheeler agricultural equipment",
          "Government employee in household","Government-registered non-agricultural enterprise",
          "Income-tax-paying household","Professional-tax-paying household"]
        rule("listed","Household verified as eligible in the updated PMAY-G list?","I",evidence="Verified list entry and housing-deprivation assessment",planning=True)
        rule("single_household","Does this estimate cover exactly one household?","IV",planning=True)
        rule("components","Household exclusion conditions present","II","none_of",prohibited,"Compliance")
        rule("exclusions_clear","All ten revised exclusion criteria checked and absent?","II",planning=True)
        rule("kcc","Kisan Credit Card credit limit (₹)","II.iii","lt",50000,planning=True)
        rule("monthly_income","Highest monthly income of any family member (₹)","II.vi","lte",15000,planning=True)
        rule("irrigated_acres","Irrigated land owned (acres)","II.ix","lt",2.5,planning=True)
        rule("unirrigated_acres","Unirrigated land owned (acres)","II.x","lt",5,planning=True)
        rule("selection","Current household selection and target allocation confirmed?","I",group="Approvals",evidence="Selection and allocation reference")
        rule("first_time","First-time beneficiary status checked for prioritisation?","III",group="Documents",evidence="Beneficiary history verification")
        survey=["Verified housing deprivation and eligible list entry","Household assets, land, income and prior assistance"]
        refs=["I","II","IV","I","I","IV","I"]
        docs=["Household concept and list entry","Revised ten-criterion verification","House plan and eligible estimate","Selection and allocation reference","Block office beneficiary record","Sanction and payment record","Construction milestone record"]
        actions=["Identify a listed household and confirm the scope is one house.",
          "Verify housing deprivation and every revised exclusion.",
          "Prepare the house plan and cost through the block office.",
          "Verify selection and the current target allocation.",
          "Confirm the registration procedure with the block rural housing office.",
          "Record the sanctioned unit assistance and payment milestones.",
          "Track construction and completion through the implementing authority."]
        limit=120000
        share=100
        portal="Block rural housing office / AwaasSoft · https://pmayg.dord.gov.in/"
        timeline="FY 2024–25 to FY 2028–29 · local selection and sanction required"
        work_ref,finance="I","IV"
    elif key==ROAD:
        cite("2.1",4,"This screen covers unconnected plain-area habitations with at least 500 people in Census 2011. Special categories need separate scrutiny.")
        cite("3.1–3.4",5,"Previously connected habitations are excluded even if the road is now poor. An unconnected plains habitation must be at least 500 metres from an all-weather road or connected habitation.")
        cite("3.6",6,"Use Census 2011 population certified by the competent field authority and the guideline's clustering method.")
        cite("3.8",6,"The programme provides single road connectivity.")
        cite("2.4",5,"Do not duplicate connectivity financed by PM-JANMAN or Vibrant Villages Programme.")
        cite("4.1",7,"Tamil Nadu construction cost sharing is 60% Union and 40% State. Maintenance is borne by the State. No project ceiling is encoded.")
        cite("5.1–5.4",7,"Survey, updated district roads plan, Core Network and priority list precede project selection. See pages 8–9 for details.")
        cite("5.5–5.8",9,"District Panchayat and state scrutiny precede final DPR preparation.")
        cite("6.1–6.3",10,"Conduct the transect walk and Gram Sabha consultation and attach the records to the DPR.")
        cite("2.3",5,"Include five-year maintenance with the construction contract and arrange a further five years of maintenance.")
        works={"New all-weather road to an unconnected habitation":["unconnected habitation","unconnected village","new road connectivity","pmgsy","all-weather connectivity"]}
        summary="New connectivity for eligible unconnected Tamil Nadu plains habitations. Repairs, second connections and special-area thresholds are outside this screen."
        funding="Construction sharing is 60% Union and 40% State. Approved DPR and allocation determine funding. No fixed project grant estimate."
        prohibited=["Repair of previously connected road","Second all-weather connection","Connectivity already financed by PM-JANMAN or VVP"]
        rule("plains","Does the habitation fall under the ordinary plains criterion?","2.1",planning=True)
        rule("population","Certified Census 2011 habitation/cluster population","3.6","gte",500,evidence="Certified Census 2011 and clustering record",planning=True,whole=True)
        rule("distance","Distance to all-weather road or connected habitation (metres)","3.1–3.4","gte",500,planning=True)
        rule("never_connected","Has the habitation never received all-weather connectivity?","3.1–3.4",planning=True)
        rule("no_duplicate","No PM-JANMAN, VVP or other duplicate connectivity claim?","2.4",planning=True)
        rule("components","Excluded road proposals","3.8","none_of",prohibited,"Compliance")
        rule("network","Included in the verified Core Network and CNCPL?","5.1–5.4",group="Documents",evidence="Road code and approved CNCPL")
        rule("consultation","Transect walk and Gram Sabha records attached?","6.1–6.3",group="Documents",evidence="Minutes, photographs and alignment record")
        rule("approvals","District Panchayat and state proposal scrutiny completed?","5.5–5.8",group="Approvals",evidence="District and state scrutiny records")
        rule("maintenance","Construction and subsequent maintenance commitments recorded?","2.3",group="Approvals",evidence="Maintenance contract and State commitment")
        survey=["Census 2011 population and habitation clustering","Previous connectivity and distance survey","Core Network, alignment and transect-walk findings"]
        refs=["2.1","5.1–5.4","6.1–6.3","5.5–5.8","5.1–5.4","4.1","2.3"]
        docs=["Habitation and connectivity record","DRRP, Core Network and CNCPL","DPR and transect-walk records","District and State scrutiny records","PIU proposal and OMMAS record","Sanctioned construction allocation","Construction and maintenance contract"]
        actions=["Identify the eligible unconnected habitation.",
          "Update the road network and priority list through the PIU.",
          "Prepare the DPR after consultation and state scrutiny prerequisites.",
          "Verify district and state recommendations and obtain all required clearances.",
          "Submit through PIU and SRRDA using the prescribed proposal process.",
          "Confirm the sanctioned estimate, Union/State shares and release conditions.",
          "Execute with quality controls and the stipulated maintenance arrangements."]
        portal="PIU / SRRDA · OMMAS and GeoSadak"
        timeline="FY 2024–25 to FY 2028–29 · project sanction required"
        work_ref,finance="2.1","4.1"
    else:
        cite("1.2.1–1.2.3",42,"JJM 2.0 runs to December 2028 and covers sustainable rural tap-water service.")
        cite("3.2.1",122,"Implementation and reforms are planned through the State CIRP.")
        cite("3.2.4",131,"Funding depends on CIRP milestones, validated progress and approved annual plans.")
        cite("3.2.5",131,"Commissioning requires a minimum 15-day trial and GP/VWSC capacity building. See page 132 for continuation.")
        cite("3.3.2",133,"Central assistance excludes retrofitting. Funding modes depend on scheme category.")
        cite("3.3.8",136,"Tamil Nadu coverage funding uses a 50:50 Union–State sharing pattern. Allocation and admissibility determine the amount.")
        cite("3.3.3",133,"Validate the scheme in the GIS-linked registry and certify technical compliance. See page 134.")
        cite("3.3.6.A",135,"Ordinary coverage assistance is restricted to SLSSC schemes sanctioned by 31 March 2024 and recorded on IMIS. NRDWP and retrofitting are excluded. New PM-JANMAN/DA-JGUA cases need separate scrutiny.")
        works={"Completion of an approved ongoing rural tap-water scheme":["drinking water","water supply","tap connections","water pipeline","jjm","jal jeevan mission","குடிநீர்"]}
        summary="Completion of an already approved coverage scheme. New schemes, retrofitting, NRDWP and special programme exceptions require separate review."
        funding="Coverage uses 50:50 Union–State sharing in Tamil Nadu. Scheme allocation and payment mode require CIRP/AAP verification. No fixed grant estimate."
        prohibited=["Retrofitting scheme","NRDWP scheme","New ordinary coverage scheme"]
        rule("approved_2024","SLSSC sanction dated on or before 31 March 2024 and recorded on JJM-IMIS?","3.3.6.A",evidence="Sanction date and IMIS scheme ID",planning=True)
        rule("not_retrofit","Proposal excludes retrofitting and NRDWP schemes?","3.3.6.A",planning=True)
        rule("cirp","Scheme included in the approved current CIRP/AAP?","3.2.4",evidence="CIRP/AAP entry",planning=True)
        rule("components","Excluded coverage components","3.3.6.A","none_of",prohibited,"Compliance")
        rule("registry","GIS-linked scheme identity and non-overlapping service area verified?","3.3.3",group="Documents",evidence="Sujalam Bharat scheme registry")
        rule("technical","CPHEEO design compliance certified?","3.3.3",group="Approvals",evidence="State technical certification")
        rule("milestones","Scheme-specific completion deadlines and release milestones verified?","3.2.4",group="Approvals",evidence="Approved implementation matrix")
        survey=["Original SLSSC sanction and IMIS scheme identifier","Service area, existing connections and water-source sustainability","CIRP milestones, technical compliance and O&M arrangements"]
        refs=["1.2.1–1.2.3","3.3.6.A","3.3.3","3.2.1","3.2.4","3.3.2","3.2.5"]
        docs=["Approved scheme scope","Sanction and IMIS record","Technical scheme design","CIRP/AAP approval","Scheme-wise progress record","Sanction and payment-mode record","Trial-run and handover records"]
        actions=["Define the existing approved rural service area.",
          "Verify sanction, original coverage and remaining works.",
          "Confirm technical design, eligible costs and source sustainability.",
          "Check inclusion in the State implementation and reform plan.",
          "Submit scheme progress through the implementing department.",
          "Verify allocation, funding mode and release milestones.",
          "Commission, complete the trial run and record handover and O&M arrangements."]
        portal="State water implementing agency / JJM IMIS and SNA-SPARSH"
        timeline="Mission through December 2028 · scheme-specific deadlines can be earlier"
        work_ref,finance="3.3.6.A","3.3.2"
    rule("work","Proposed activity",work_ref,"in",list(works),planning=True)
    rule("location","Project location in Tamil Nadu",work_ref,"in",location)
    rule("beneficiary","Applicant / project owner",work_ref,"in",owner)
    rule("eligible_cost","Verified eligible estimate (₹)",finance,"positive",0,"Financial","Certified estimate")
    rule("requested_funding","Requested scheme assistance (₹)",finance,"lte" if limit else "nonnegative",limit or 0,"Financial")
    if limit is None:
        rule("allocation_verified","Requested assistance and cost allocation verified by the implementing authority?",finance,group="Financial",evidence="Scheme-specific sanction, apportionment and allocation")
    pathway=[dict(stage=stage,clause=ref,action=action,document=doc,
                  format="Prescribed departmental record · confirm current form",authority=source["issuer"])
             for stage,ref,action,doc in zip(STAGES,refs,actions,docs,strict=True)]
    if key==ROAD:
        pathway[2]["format"]="NRIDA DPR manual, transect-walk minutes and photographic/video records"
        pathway[4]["format"]="OMMAS proposal and MP-I / MP-II statements as applicable (§ 5.6)"
    if key==HOUSING:
        pathway[4]["format"]="Current beneficiary registration record · confirm with Block rural housing office"
    if key==WATER:
        pathway[4]["format"]="JJM IMIS scheme-wise progress and prescribed SNA-SPARSH records"
    return dict(id=key,name=source["name"],government_level="Union Government",agency=source["issuer"],
        source_url=source["url"],source_type="official",effective_date=source["starts"],
        guideline_title=source["name"]+" · reviewed partial guideline mapping",summary=summary,
        tags=[alias for aliases in works.values() for alias in aliases],work_types=list(works),work_aliases=works,
        work_clauses={work:work_ref for work in works},prohibited=prohibited,locations=location,beneficiaries=owner,
        ceiling=limit,share_percent=share,funding_pattern=funding,timeline=timeline,survey=survey,
        convergence=[],portal=portal,rules=rules,clauses=list(clauses.values()),pathway=pathway,
        documents=[r["evidence"] for r in rules if r["evidence"]],
        references=dict(work=work_ref,survey=refs[1],finance=finance),
        **({"unit_assistance":limit} if key==HOUSING else {}))

def record(key,digest):
    src=SOURCES[key]
    item=dict(id=key,name=src["name"],url=src["url"],sha256=digest,level="Union",
        issuer=src["issuer"],provenance_url=src["directory"],mapping_scope="Reviewed partial mapping")
    if digest!=src["sha256"]:
        return dict(item,summary="Guideline changed. Mapping suspended pending review.")
    scheme=build(key)
    return dict(item,scheme=scheme,summary=scheme["summary"],starts=src["starts"],expires=src["expires"],
        period_reference="Published programme period. Local selection and allocation require verification.")

