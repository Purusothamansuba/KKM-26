"""Selected provisions in the scanned annexure to Tamil Nadu G.O. (Ms) 175.

Only use these mappings for the reviewed bytes. Amounts are in whole rupees.
"""
URL = "https://tnrd.tn.gov.in/project/go_files/3_10_2026_175_en.pdf"
SHA256 = "93ff24a6a8984c5462b23f94279ccae5efd65e381600539d55e647b33f1da585"
PUBLIC = "TN-NNT-PUBLIC"
PARTNER = "TN-NNT-PARTNER"
MODES = {PUBLIC: "Public participation", PARTNER: "Partners in Development"}
STANDARD = "Other rural habitation"
SPECIAL = "SC/ST habitation"
LOCATIONS = ["Rural Village Panchayat"]
OWNERS = ["Government / Panchayat"]
STAGES = ("Concept", "Survey", "DPR", "Approvals", "Application", "Funding", "Implementation")

# Work, original provision, PDF page, discovery terms. The limited list intentionally
# excludes irrigation tank works with their separate threshold and Government Orders.
WORKS = {
    PUBLIC: [
        ("Government school classroom construction", "F.3.i.a", 6, ["classroom","classrooms","school building","பள்ளி"]),
        ("Government school toilets", "F.3.i.a", 6, ["school toilet","school toilets"]),
        ("Anganwadi construction", "F.3.i.b", 6, ["anganwadi"]),
        ("Community hall with kitchen and dining hall", "F.3.i.b", 6, ["community hall"]),
        ("Public park or playground", "F.3.i.f", 6, ["park","playground"]),
        ("Drinking water supply", "F.3.iii.a", 7, ["water supply","drinking water","குடிநீர்","water pipeline"]),
        ("Cement concrete road", "F.3.iv", 7, ["road","roads","சாலை"]),
        ("Upgrade gravel or WBM road to bituminous standard", "F.3.iv", 7, ["road upgrade","bituminous"]),
        ("Renew worn bituminous road", "F.3.iv", 7, ["road renewal"]),
        ("Bridge or culvert", "F.3.iv", 7, ["bridge","bridges","culvert","culverts"]),
        ("Street paving with blocks or cement concrete", "F.3.iv", 7, ["paving","pavement","paver blocks"]),
        ("Local body solid or liquid waste management", "F.3.v", 7, ["waste","garbage","குப்பை"]),
        ("Waste segregation shed", "F.3.v", 7, ["segregation","segregation shed"]),
        ("Waste collection tricycle, e-cart or mini lorry", "F.3.v", 7, ["waste collection","e-cart"]),
        ("Government school repair or renovation", "F.3.viii", 7, ["school repair","school renovation"]),
    ],
    PARTNER: [
        ("Village playground or mini stadium", "G.2.i", 13, ["playground","stadium","sports"]),
        ("Community hall or public square", "G.2.ii", 13, ["community hall","public square"]),
        ("Public library or additional classroom", "G.2.iii", 13, ["public library","classroom","classrooms","பள்ளி"]),
        ("Village streetlight grid replacement or modernisation", "G.2.iv", 13, ["street lights","street lighting","streetlights"]),
        ("Village industrial cluster", "G.2.vi", 13, ["industrial cluster"]),
    ],
}

def minimum(cost, habitation):
    if habitation not in (STANDARD, SPECIAL) or type(cost) not in (int,float) or not 0 < cost <= 1e12 or int(cost)!=cost:
        return None
    divisor = 5 if habitation == SPECIAL else 3
    return (int(cost) + divisor - 1) // divisor

def build(key):
    public = key == PUBLIC
    name = "Namakku Naame Thittam · " + MODES[key]
    rules, clauses = [], {}
    def cite(ref, page, text):
        clauses[ref] = dict(id=ref, page=page, text=text, url=f"{URL}#page={page}")
    def rule(field, label, ref, op="eq", value=True, group="Eligibility", evidence=None, plan=False):
        kind = {"in":"select","eq":"boolean","none_of":"multi"}.get(op,"number")
        rules.append(dict(id=field,field=field,label=label,operator=op,value=value,clause=ref,
                          category=group,kind=kind,evidence=evidence,planning=plan))

    works = {}
    for work, ref, page, _ in WORKS[key]:
        works[work] = ref
        cite(ref, page, ", ".join(w for w,r,_,_ in WORKS[key] if r==ref)+".")
    tags = ["nnt","namakku naame thittam","நமக்கு நாமே"] + [t for *_,terms in WORKS[key] for t in terms]
    cite("B.ii–C",4,"Rural programme for 2026–27 through 2030–31. This order replaces prior guidelines immediately.")
    cite("D.vi",5,"Infrastructure must deliver long-term public benefit.")
    cite("E",5,"Public participation and Partners in Development are separate implementation modes.")
    cite("H–I",15,"Record and hand over the asset. Generate a TNRD work ID after administrative sanction.")
    work_ref = "F.3" if public else "G.2"
    cite(work_ref,6 if public else 13,"Only selected listed works are covered by this checklist. Refer other proposals for review.")
    rule("work","Proposed work",work_ref,"in",list(works),plan=True)
    rule("location","Location in Tamil Nadu","B.ii–C","in",LOCATIONS)
    rule("beneficiary","Public asset owner in this checklist","D.vi","in",OWNERS)
    rule("public_use","Is the asset for long-term public use?","D.vi",plan=True)
    if public:
        tags += ["community contribution","public participation"]
        summary = "Community-backed rural public works. The estimate depends on the habitation and public contribution. Separate tank and self-execution rules are outside this checklist."
        funding = "Public contribution of at least ⅓, or ⅕ in SC/ST habitations"
        cite("D.v / F.1.i–ii",5,"Use habitation classification. The minimum public share is one third, reduced to one fifth for predominantly SC/ST habitations.")
        cite("F.1.iii",5,"Exclude money from local bodies, universities and CSR funds of state public sector undertakings.")
        cite("F.2.i–iii",5,"Apply to the Collector with work and contribution consent. Need and feasibility precede detailed estimates.")
        cite("F.2.iv–vi",5,"Confirm receipt in the NNT account and applicable permissions before sanction. Obtain concurrence from the maintaining authority.")
        cite("F.4.i–ii",8,"A permanent structure requires owner permission. Donors acquire no rights over the property.")
        cite("F.5.i–ix",8,"Exclude land purchase, retrospective claims, commercial works, recurring costs and individual benefit. Check the listed exceptions.")
        cite("F.5.x–xii",9,"Exclude religious premises, ordinary desilting and roads left at gravel or WBM standard.")
        cite("F.6.i",9,"Use an approved rate schedule and detailed estimate. Other Union or state funding requires compatible rules.")
        cite("F.6.ii–iii",9,"Confirm tender requirements before execution. Contributor-led execution is separately regulated.")
        cite("F.8.x–xii",12,"Acknowledge public receipts. Release 75% with sanction and the remainder after the utilisation certificate.")
        prohibited=["Land acquisition or compensation","Reimbursement for completed or partly completed work",
                    "Commercial establishment","Individual or family benefit","Recurring expenditure",
                    "Government residential building","Grant or loan"]
        rule("habitation","Official habitation classification","D.v / F.1.i–ii","in",[STANDARD,SPECIAL],
             evidence="Habitation classification record",plan=True)
        rule("donor_allowed","Does the contribution exclude all barred sources?","F.1.iii",plan=True)
        rule("components","Does the proposal include excluded expenditure?","F.5.i–ix","none_of",prohibited,"Compliance")
        rule("site","Free of religious-site, desilting and unfinished road exclusions?","F.5.x–xii",group="Compliance")
        rule("permission","Owner consent obtained where required and no donor property rights?","F.4.i–ii",group="Compliance")
        rule("eligible_cost","Approved estimate (₹)","F.6.i","positive",0,"Financial","Detailed rate estimate")
        rule("public_contribution","Actual public contribution (₹)","D.v / F.1.i–ii","nonnegative",0,"Financial","Contribution receipt")
        rule("requested_funding","Requested NNT grant (₹)","F.6.i","nonnegative",0,"Financial")
        rule("application","Application with contribution consent submitted?","F.2.i–iii",group="Documents",evidence="Signed application")
        rule("sanction","Contribution realised and required permissions obtained before sanction?","F.2.iv–vi",group="Approvals",evidence="Sanction and deposit references")
        survey=["Site, public need and feasibility","Maintaining authority and applicable permissions","Approved rate schedule and estimate"]
        agency="District Collector and implementing department"
        steps=[
            ("F.2.i–iii","Submit the proposed work and contribution consent to initiate scrutiny.","Work request","Signed application","District Collector"),
            ("F.2.i–iii","Check local need, ownership and feasibility.","Feasibility assessment","Site findings","District Collector"),
            ("F.6.i","Prepare quantities and estimate against current rates.","Detailed estimate","Rate schedule","Implementing department"),
            ("F.2.iv–vi","Obtain permissions and verify receipt before sanction.","Permissions and contribution receipt","Department records","District Collector"),
            ("H–I","Record the sanctioned proposal and obtain a work ID.","Administrative sanction","TNRD entry","Implementing authority"),
            ("F.8.x–xii","Check first release and certify utilisation for the balance.","Utilisation certificate","District accounts","District Collector"),
            ("F.6.ii–iii","Follow applicable tender rules and arrange handover.","Tender and asset records","Department register","Local body or department")]
    else:
        tags+=["partners in development","CSR"]
        summary="Partner-funded works in assigned villages, executed directly or via the DRDA. Verify the binding project agreement and maintenance commitment."
        funding="Partner funds the project. No state grant estimated"
        cite("G",12,"The partner provides project funds and may execute directly or via the DRDA.")
        cite("G.3",13,"Match the village and objectives to the partner allocation in Annexure A.")
        cite("G.4",13,"Choose partner execution or DRDA entrustment. For DRDA delivery transfer capital matching the estimate (page 14).")
        cite("G.5",14,"The partner bears operation and maintenance costs for an agreed three or five years with handover terms.")
        cite("G.7.i–ii",14,"DRDA validates the site and its technical wing certifies the design and cost.")
        cite("G.7.iii",14,"Sign the project agreement with DRDA before any construction or transfer. The master agreement alone is insufficient.")
        cite("G.8.ii",15,"Financial obligations depend on a signed district agreement tied to final quantities.")
        cite("G.8 / Annexure",15,"Sign the departmental MoU using the annexed model on page 16. Exclusive CSR water restoration follows separate orders.")
        cite("G.3 / G.7.iii",13,"Work must match the allocation. Construction and transfers require the signed agreement on page 14.")
        prohibited=["Work outside assigned villages","Construction or transfer before field agreement"]
        rule("assigned","Village and work in signed Annexure A?","G.3",evidence="Annexure A",plan=True)
        rule("delivery","Execution route","G.4","in",["Direct partner execution","Entrusted to DRDA"],plan=True)
        rule("maintenance","Agreed partner maintenance term","G.5","in",["3 years","5 years"],evidence="Maintenance and handover terms",plan=True)
        rule("components","Any excluded actions?","G.3 / G.7.iii","none_of",prohibited,"Compliance")
        rule("eligible_cost","Certified project estimate (₹)","G.7.i–ii","positive",0,"Financial","Certified estimate")
        rule("partner_funds","Confirmed partner capital (₹)","G","positive",0,"Financial","Partner funding commitment",plan=True)
        rule("requested_funding","Requested state grant under this partner route (₹)","G","lte",0,"Financial")
        rule("mou","Departmental MoU signed?","G.8 / Annexure",group="Documents",evidence="Signed MoU")
        rule("agreement","Separate project agreement signed before work or payment?","G.7.iii",group="Approvals",evidence="Partner and DRDA agreement")
        survey=["Partner and assigned village","DRDA site validation","Project quantities and maintenance terms"]
        agency="Partner agency and district DRDA"
        steps=[
            ("G.2","Choose a listed public asset.","Project scope","Concept note","Partner agency"),
            ("G.3","Match village and goals to the assignment.","Allocation schedule","Annexure A","Partner and department"),
            ("G.7.i–ii","Validate design, quantities and costs.","Technical estimate","Certified schedule","DRDA technical wing"),
            ("G.8 / Annexure","Record departmental partnership.","MoU","Annexure on page 16","Department and partner"),
            ("G.7.iii","Sign a project-specific agreement before work or transfers.","Field agreement","Signed district agreement","Partner and DRDA"),
            ("G.8.ii","Confirm funding against final quantities.","Capital commitment","Agreement and quantities","Partner agency"),
            ("G.5","Deliver works, maintain the asset and arrange handback.","Service and handover terms","Field agreement","Partner agency")]
    pathway=[dict(stage=stage,clause=ref,action=action,document=doc,format=fmt,authority=authority)
             for stage,(ref,action,doc,fmt,authority) in zip(STAGES,steps,strict=True)]
    return dict(id=key,name=name,summary=summary,government_level="Tamil Nadu",agency=agency,
                guideline_title="Tamil Nadu G.O. (Ms) 175 of 05.11.2026 · "+MODES[key],source_url=URL,
                source_type="official",effective_date="2026-11-05",tags=tags,work_types=list(works),
                work_clauses=works,prohibited=prohibited,locations=LOCATIONS,beneficiaries=OWNERS,
                ceiling=None if public else 0,share_percent=None if public else 0,funding_pattern=funding,
                timeline="Through FY 2030–31 · confirm district schedule",survey=survey,convergence=[],
                portal="TNRD work register after sanction" if public else "District DRDA",rules=rules,
                clauses=list(clauses.values()),pathway=pathway,documents=[r["evidence"] for r in rules if r["evidence"]],
                references=dict(work=work_ref,survey=steps[1][0],finance="D.v / F.1.i–ii" if public else "G"))

