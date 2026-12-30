"""Reviewed mappings for the two MNRE components in Tamil Nadu."""
def build(item,pages):
    village=item["id"]=="MNRE-MSV"
    clauses=[]
    rules=[]
    def cite(ref,page,anchor,summary):
        if anchor not in pages[page]:
            raise ValueError("Missing source provision "+ref)
        clauses.append(dict(id=ref,page=page,text=summary,url=item["url"]+"#page="+str(page)))
    def rule(field,label,ref,op="eq",value=True,category="Eligibility",evidence=None):
        kind={"eq":"boolean","in":"select","none_of":"multi"}.get(op,"number")
        rules.append(dict(id=field,field=field,label=label,clause=ref,operator=op,value=value,
                          category=category,kind=kind,evidence=evidence,whole=(field=="population")))
    cite("1.1",2,"FY 2026-27","The programme implementation period runs through FY 2026–27.")
    if village:
        cite("4",3,"more than 5,000","In Tamil Nadu the revenue village must exceed 5,000 residents in the latest published census.")
        cite("5",3,"State Renewable Energy Development Agency","The state renewable energy agency or state nominee implements the component.")
        cite("6.6",5,"converge funds","The district committee may coordinate departmental, district or CSR resources during mobilisation.")
        cite("6.7",5,"6 months","Measure distributed renewable capacity inside village boundaries after the six-month competition.")
        cite("6.8",5,"maximum overall RE capacity","The district selects the village with the highest assessed capacity.")
        cite("7.1",5,"1 crore","The selected village receives up to ₹1 crore across its projects.")
        cite("7.2",6,"Detailed Project Report","The implementing agency prepares the village DPR after selection.")
        cite("7.3",6,"100%","Public projects can receive full support. Collectives must contribute at least 10%. Individual assistance is excluded.")
        cite("7.4",6,"Government Building Rooftop","The DPR can cover community plants, public lighting, government rooftops and other solar technologies.")
        cite("7.6",7,"owned and operated","The Panchayat or community collective must own and operate grant assets.")
        cite("7.10",7,"approval of the District","District Level Committee approval precedes implementation.")
        cite("7.11",7,"within one year","Complete implementation within one year of approval under committee oversight.")
        cite("8.1",8,"National portal","The implementing agency requests funds from the national agency via the scheme portal.")
        cite("8.2",8,"40%","Release in 40%, 40% and 20% instalments subject to milestones.")
        summary="Public projects in the district’s selected Model Solar Village. The ₹1 crore limit covers the entire village. Collective proposals require separate review."
        works=["Government building rooftop solar","Community solar plant","Solar public lighting","Solar agricultural pump","Other public solar technology"]
        survey=["Revenue village and census population","Installed renewable capacity within village boundaries","District selection record"]
        agency="State renewable energy agency or designated implementing agency"
        refs=["4","6.7","7.2","7.10","8.1","8.2","7.11"]
        locations=["Rural Village Panchayat"]
        rule("revenue","Is this a Tamil Nadu revenue village?","4")
        rule("population","Latest published census population (people)","4","gt",5000,evidence="Census record")
        rule("selected","Selected as the district winner?","6.8",evidence="District selection record")
        rule("ownership","Will the Panchayat own and operate the public assets?","7.6")
        rule("dpr","Village DPR prepared?","7.2",category="Documents",evidence="Village DPR")
        rule("approval","District Level Committee approved the DPR?","7.10",category="Approvals",evidence="DLC approval")
        rule("allocated","CFA already allocated to other village projects (₹)","7.1","lte",10000000,"Financial")
        limit=10000000
        work,owner,finance="7.4","7.3","7.1"
        prohibited=["Individual beneficiary assistance"]
    else:
        cite("1.2",2,"31st December, 2025","The original central saturation target was December 2025. Confirm the current departmental plan.")
        cite("2.2",3,"State/UT Government buildings","Covers rooftop solar on central and state government buildings.")
        cite("3.1",3,"No Central Financial Assistance","No central financial assistance for government buildings under this component. Follow the departmental plan.")
        cite("3.12",5,"fully owned","Check full ownership by the department or a covered government entity.")
        cite("3.13",6,"rooftop utilization rights","Confirm roof usage rights where contracts restrict use.")
        cite("3.16",6,"structural stability","Assess site, roof safety, usable space, electricity use and billing.")
        cite("3.16(c–d)",7,"capacity deployment","The implementation partner estimates capacity and the department selects the approach.")
        cite("4.1",7,"mutually decided","Agree the deployment mechanism with the implementation partner.")
        summary="Government rooftops under departmental control. No central subsidy under this component. Verify ownership and current implementation authority."
        works=["Government building rooftop solar"]
        survey=["Building ownership and roof rights","Usable roof area and structural safety","Consumption and billing history"]
        agency="Implementing department and scheme implementation partner"
        refs=["2.2","3.16","3.16(c–d)","4.1","3.1","3.1","3.16(c–d)"]
        locations=["Rural Village Panchayat","Urban municipality","Other location"]
        rule("ownership","Fully owned by a covered ministry, department or affiliated entity?","3.12",evidence="Ownership record")
        rule("rights","Roof rights confirmed for deployment?","3.13",evidence="Rights assessment")
        rule("survey","Site assessment completed?","3.16",category="Documents",evidence="Baseline assessment")
        rule("approval","Included in departmental implementation plan?","3.1",category="Approvals",evidence="Department plan")
        limit=0
        work,owner,finance="2.2","3.12","3.1"
        prohibited=["Private household project"]
    beneficiaries=["Government / Panchayat"]
    rule("work","Proposed activity",work,"in",works)
    rule("location","Site location","4" if village else work,"in",locations)
    rule("beneficiary","Public project owner (confirm coverage separately)",owner,"in",beneficiaries)
    rule("components","Excluded from this route",owner,"none_of",prohibited,"Compliance")
    rule("requested_funding","Requested central assistance (₹)",finance,"lte",limit,"Financial")
    if village:
        rule("eligible_cost","Eligible public project cost (₹)","7.3","positive",0,"Financial")
    steps=[]
    for stage,ref in zip(["Concept","Survey","DPR","Approvals","Application","Funding","Implementation"],refs):
        steps.append(dict(stage=stage,clause=ref,action=next(c["text"] for c in clauses if c["id"]==ref),
                          document="Confirm with agency",format="Confirm with agency",authority=agency))
    return dict(id=item["id"],name=item["name"],summary=summary,government_level="Union Government",agency=agency,
        guideline_title=item["name"]+" · MNRE operational guidelines",source_url=item["url"],source_type="official",
        effective_date="2024-08-09" if village else "2024-07-03",tags=["solar","rooftop","solarise","solarize","சூரிய"]+
        (["model solar village","solar lighting"] if village else ["government buildings"]),work_types=works,
        prohibited=prohibited,locations=locations,beneficiaries=beneficiaries,ceiling=limit,share_percent=100 if village else 0,
        timeline="6-month competition, implementation within one year of DPR approval" if village else "Original central target Dec 2025 · confirm current plan",
        survey=survey,convergence=[],portal="PM Surya Ghar national portal" if village else "Departmental route",
        rules=rules,clauses=clauses,pathway=steps,documents=[r["evidence"] for r in rules if r["evidence"]],
        references=dict(work=work,survey=refs[1],finance=finance))
