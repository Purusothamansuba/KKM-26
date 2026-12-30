"""Transparent retrieval, guideline-backed planning, and deterministic validation."""
import re, math, uuid, unicodedata
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from . import repository as repo, namakku

def normalized(s):
    return unicodedata.normalize("NFKC",str(s)).casefold()
def phrase_match(phrase,text):
    return bool(re.search(r"(?<!\w)"+re.escape(normalized(phrase))+r"(?!\w)",normalized(text)))
def phrases(text, terms):
    return [term for term in terms if phrase_match(term, text)]


def work_scope(objective, scheme):
    """Return evidence of a supported activity and the compatible checklist choices."""
    key = scheme["id"]
    works = scheme["work_types"]
    if scheme.get("work_aliases"):
        choices=[work for work, aliases in scheme["work_aliases"].items()
                 if phrases(objective,[work,*aliases])]
        return choices,choices
    if key in namakku.MODES:
        matches = []
        choices = []
        for work, ref, _, aliases in namakku.WORKS[key]:
            terms = [work, *aliases]
            if ref == "F.3.iv" and "road" in work:
                terms.extend(["road", "roads", "சாலை"])
            if ref == "F.3.viii" and phrases(objective, ["repair","restore","renovate","renovation"]):
                terms.extend(["school", "schools"])
            if ref == "F.3.iii.a":
                terms.extend(["tap connections", "drinking-water"])
            if ref == "G.2.iv":
                terms.extend(["streetlight","street light","streetlighting"])
            if work in works and (found := phrases(objective, terms)):
                matches.extend(found)
                choices.append(work)
        if choices:
            return list(dict.fromkeys(matches)), choices
        # A direct scheme lookup can start a work selection, but an unrelated
        # project mentioning the programme must not bypass the activity check.
        names = ["nnt", "namakku naame thittam", "நமக்கு நாமே", normalized(namakku.MODES[key])]
        if objective in names or objective == normalized(scheme["name"]):
            return [objective], works
        return [], []

    if key in {"MNRE-MSV", "MNRE-GOV"}:
        solar = phrases(objective, ["solar", "solarise", "solarize", "solarisation", "solarization",
                                    "photovoltaic", "rooftop pv", "சூரிய", "pm surya ghar"])
        if not solar:
            return [], []
        if key == "MNRE-GOV":
            building = phrases(objective, ["roof", "rooftop", "rooftops", "building", "buildings",
                                           "schools", "school", "offices", "office", "hospital"])
            if not building and objective not in ("solar", "pm surya ghar", "சூரிய"):
                return [], []
            solar += building
        return solar, works

    # Keep the original free-text retrieval for legacy local records.
    return phrases(objective, scheme["tags"]), works


def rank(objective, schemes, *, planning=False):
    if not schemes:
        return []
    text = " ".join(normalized(objective).split())
    if not text or not any(c.isalnum() for c in text):
        return []
    corpus = [s["name"]+" "+s.get("search_text",s["summary"])+" "+" ".join(s["tags"]+s["work_types"]) for s in schemes]
    model = TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),sublinear_tf=True)
    X = model.fit_transform(corpus+[text])
    similarities = cosine_similarity(X[-1],X[:-1]).ravel()
    results = []
    for s,score in zip(schemes,similarities):
        if planning:
            matched, choices = work_scope(text, s)
            if s.get("source_type")=="official" and not matched:
                continue
        else:
            # Category words in a programme name do not match every programme
            # in that category. Keep direct category searches available.
            terms = [t for t in s["tags"] if t not in s.get("categories",[]) or normalized(t)==text]
            matched = phrases(text, [s["name"], *terms])
            # An official title may include a suffix such as " - Grameen".
            if len(text.split()) >= 2 and phrase_match(text, s["name"]):
                matched = list(dict.fromkeys([text, *matched]))
        if matched or score>=0.13:
            hit = dict(scheme=s,score=round(min(1,float(score)+0.12*len(matched)),3),matched=matched)
            if planning:
                hit["compatible_work"] = choices
            results.append(hit)
    return sorted(results,key=lambda x:(-x["score"],x["scheme"]["id"]))

def clause(s,id):return next((dict(c) for c in s["clauses"] if c["id"]==id),{"id":id,"text":"Reference unavailable"})
def ceiling(s,cost):
    if cost is None or s.get("ceiling") is None or s.get("share_percent") is None:
        return None
    return min(s["ceiling"],math.floor(cost*(s["share_percent"]/100)))
def plan(objective,budget,location,owner,baseline,schemes):
    matches=rank(objective,schemes,planning=True)
    comparisons=[]
    questions=[]
    for hit in matches:
        s=hit["scheme"]
        issues=[]
        if location and location not in s["locations"]:issues.append("Location does not match guideline")
        if owner and owner not in s["beneficiaries"]:issues.append("Beneficiary does not match guideline")
        required=[]
        if not location:required.append("Location")
        if not owner:required.append("Beneficiary")
        if budget is None:required.append("Estimated eligible cost")
        answers={"location":location,"beneficiary":owner}
        if budget is not None:
            answers["eligible_cost"]=budget
        minimum_share=None
        funding_note=s.get("funding_pattern")
        limit=None if s["id"]==namakku.PUBLIC else ceiling(s,budget)
        if bool(s.get("references")):
            for rule in s["rules"]:
                field=rule["field"]
                if not rule.get("planning") and field not in {"ownership","population","revenue","selected","allocated"}:
                    continue
                key=s["id"]+"."+field
                raw=str(baseline.get(key,"")).strip()
                if rule["kind"]=="boolean":
                    value={"true":True,"false":False}.get(raw)
                elif rule["kind"] in {"select","text"}:
                    value=raw
                else:
                    value=float(raw) if re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,4})?",raw) else None
                    if value is not None and value.is_integer():value=int(value)
                options=rule["value"] if rule["kind"]=="select" else []
                if field=="work":
                    options=hit["compatible_work"]
                    if raw and raw not in options:
                        raw=""
                        value=None
                outcome,_=check(rule,value)
                if rule.get("whole") and as_number(value) is not None and int(value)!=value:
                    outcome="pending"
                questions.append(dict(key=key,scheme=s["name"],label=rule["label"],kind=rule["kind"],
                                      answer=raw,options=options,whole=rule.get("whole",False),clause=clause(s,rule["clause"])))
                if outcome=="pending":
                    required.append("Select work matching the objective" if field=="work" else rule["label"])
                else:
                    answers[field]=value
                    if outcome=="fail":
                        issues.append(rule["label"]+" · fails § "+rule["clause"])
            if s["id"]=="MNRE-MSV" and limit is not None:
                limit=min(limit,s["ceiling"]-answers.get("allocated",0))
            if s["id"]==namakku.PUBLIC:
                minimum_share=namakku.minimum(budget,answers.get("habitation"))
                if budget is not None and int(budget)!=budget:
                    required.append("Enter a whole-rupee estimate")
                if minimum_share is not None and not issues and not required:
                    limit=int(budget)-minimum_share
                    funding_note=f"Minimum public contribution ₹{minimum_share:,}. Estimate assumes this minimum and no other funds."
            if s["id"]==namakku.PARTNER and budget is None:
                required.append("Estimated cost to check partner coverage")
            if s["id"]==namakku.PARTNER and budget is not None and "partner_funds" in answers:
                if answers["partner_funds"]<budget:
                    issues.append("Partner commitment falls short of the estimate · § G")
            if issues or required:
                limit=None
        # Eligibility failures and missing declarations suppress financial claims
        # for every repository record, including legacy imported records.
        if issues or required:
            limit=None
        status="ineligible" if issues else "needs_information" if required else "potential_match"
        comparisons.append(dict(**hit,status=status,issues=issues,missing=required,eligible_cost_assumption=budget,
                                prefill=answers,max_funding=limit,funding_note=funding_note,
                                minimum_public_contribution=minimum_share if limit is not None else None,
                                balance=(0 if s["id"]==namakku.PARTNER else budget-limit) if limit is not None else None))
    # Keep pending routes for questions and surveys only. Never promote them to
    # recommendations, pathways or even conditional funding combinations.
    candidates=[x for x in comparisons if x["status"]!="ineligible"]
    viable=[x for x in candidates if x["status"]=="potential_match"]
    viable.sort(key=lambda x:(x["balance"] is None,
                             x["balance"] if x["balance"] is not None else 0,
                             -x["max_funding"] if x["max_funding"] is not None else 0,
                             -x["score"],x["scheme"]["id"]))
    selected=viable[0] if viable else None
    pairs=[]
    for i,a in enumerate(viable):
        for b in viable[i+1:]:
            sa,sb=a["scheme"],b["scheme"]
            if sb["id"] in sa["convergence"] and sa["id"] in sb["convergence"]:
                pairs.append({"schemes":[sa["id"],sb["id"]],"names":[sa["name"],sb["name"]],"clauses":[clause(sa,"7.1"),clause(sb,"7.1")],"condition":"Potential only. Verify both guidelines, distinct expenditure, eligibility and no double claim before combining."})
    for hit in viable:
        scheme=hit["scheme"]
        if scheme["id"]==namakku.PUBLIC:
            pairs.append(dict(schemes=[scheme["id"]],names=[scheme["name"],"Compatible Union or state programme"],
                clauses=[clause(scheme,"F.6.i")],condition="Confirm both programmes permit the proposed split. Keep the required public share and document distinct costs. No matching grant is assumed."))
        if scheme["id"]=="MNRE-MSV" and any(c["id"]=="6.6" for c in scheme["clauses"]):
            pairs.append(dict(schemes=[scheme["id"]],names=[scheme["name"],"District, departmental or CSR resources"],
                clauses=[clause(scheme,"6.6")],condition="Ask the district committee about mobilisation support. Verify the other funding source and keep costs separate."))
    surveys={}
    for x in candidates:
        s=x["scheme"]
        for q in s["survey"]:
            surveys.setdefault(q,[]).append({"scheme_id":s["id"],"clause":clause(s,s.get("references",{}).get("survey","6.1"))})
    pathway=[]
    if selected:
        s=selected["scheme"]
        for step in s["pathway"]:
            pathway.append({**step,"portal":s["portal"],"reference":clause(s,step["clause"]),"scheme":s["id"]})
    strategy="No qualifying candidate in the current repository. Refine your objective or review the eligibility answers."
    if candidates and not selected:
        strategy="Complete the missing eligibility answers before choosing a funding route."
    if selected:
        strategy="Prioritise "+selected["scheme"]["name"]+" for detailed review. "
        if selected["scheme"]["id"]==namakku.PARTNER:
            strategy+="The declared partner commitment covers the estimate. Check the district agreement before transferring funds."
        elif selected["scheme"]["id"]==namakku.PUBLIC:
            strategy+="Confirm the contribution with the Collector. Submit the application before the feasibility assessment. The estimate depends on district funds."
        elif selected["scheme"]["id"]=="MNRE-GOV":
            strategy+="This route provides no central subsidy. Confirm departmental financing."
        elif selected["max_funding"] is not None:
            strategy+="This route has the highest estimated contribution among comparable candidates. Confirm the allocation before proceeding."
        else:
            strategy+="Funding requires an approved allocation and cost review. No fixed project contribution is encoded."
    pathways={x["scheme"]["id"]:[
        {**step,"portal":x["scheme"]["portal"],
         "reference":clause(x["scheme"],step["clause"]),"scheme":x["scheme"]["id"]}
        for step in x["scheme"]["pathway"]] for x in viable}
    return {"selection_basis":"Compare the smallest known balance first, then scheme contribution and activity relevance. Unknown funding amounts require allocation review.",
            "pathways":pathways,"questions":questions,"objective":objective,"location":location,"beneficiary":owner,"budget":budget,"comparisons":comparisons,"recommended":selected["scheme"]["id"] if selected else None,
            "strategy":strategy,
            "convergence":pairs,"survey":[{"question":q,"references":refs,"answer":baseline.get(q,""),"complete":bool(str(baseline.get(q,"")).strip())} for q,refs in surveys.items()],"pathway":pathway,
            "note":"Discovery covers only repository records. Funding assumes the entire entered budget is eligible; actual allocation, compatibility and approvals require official review."}

def as_number(v):
    if isinstance(v,bool):return None
    if isinstance(v,(int,float)):
        try:
            if math.isfinite(v):return v
        except (OverflowError,ValueError):
            pass
    return None
def check(rule,answer):
    op,val=rule["operator"],rule["value"]
    if answer is None or answer=="" or (answer==[] and op!="none_of"):return "pending","Required information not supplied."
    if op=="in":
        if not isinstance(answer,str):return "pending","Choose a valid option."
        ok=answer in val
    elif op=="none_of":
        if not isinstance(answer,list) or not all(isinstance(x,str) for x in answer):return "pending","Select expenditure options."
        if answer: return "fail","Prohibited or unverified components selected: "+", ".join(answer)
        ok=True
    elif op in {"gt","gte","lt"}:
        if as_number(answer) is None:return "pending","Enter a finite number."
        ok=answer>val if op=="gt" else answer>=val if op=="gte" else 0<=answer<val
    elif op=="eq":
        if type(answer)!=type(val):return "pending","Provide the required value."
        ok=answer==val
    elif op in ("lte","positive","nonnegative"):
        n=as_number(answer)
        if n is None:return "pending","Enter a finite numeric amount."
        ok=(0<=n<=val if op=="lte" else n>0 if op=="positive" else n>=0)
    else: return "pending","Rule not supported; manual review required."
    return ("pass","Declared value satisfies rule.") if ok else ("fail","Declared value does not satisfy guideline.")

def evaluate(s,answers,evidence,officer):
    rows=[]
    for r in s["rules"]:
        a=answers.get(r["field"])
        status,reason=check(r,a)
        if r.get("whole") and as_number(a) is not None and int(a)!=a:
            status,reason="pending","Enter a whole number."
        if s["id"] in namakku.MODES and r["field"]=="work" and a=="Other / not listed":
            status,reason="review","Work is outside this partial mapping. Review the original annexure."
        ev=evidence.get(r["field"],"")
        if status=="pass" and r.get("evidence") and not (isinstance(ev,str) and ev.strip()):
            status,reason="pending","Evidence reference is required."
        if status=="pass" and r.get("evidence"):
            status,reason="review","Evidence reference supplied; authorised officer must verify the document."
        if r.get("manual") and status=="pass":
            status,reason="review","This declaration requires verification by the implementing authority."
        rows.append({"rule_id":r["id"],"label":r["label"],"category":r["category"],"field":r["field"],"value":a,"status":status,"reason":reason,"evidence":ev,"clause":clause(s,s.get("work_clauses",{}).get(a,r["clause"]) if r["field"]=="work" and isinstance(a,str) else r["clause"])})
    requested,cost,other=[as_number(answers.get(k)) for k in ("requested_funding","eligible_cost","other_contribution")]
    checks=[
       ("permissible","Proposed components permitted",None if "proposed_components" not in answers or not isinstance(answers["proposed_components"],list) or not answers["proposed_components"] else all(isinstance(x,str) and x in s["work_types"] for x in answers["proposed_components"]),"Each component must be on the permissible work list.","3.1"),
    ]
    if not s.get("references"):
        components=answers.get("proposed_components")
        work=answers.get("work")
        if isinstance(components,list) and components and isinstance(work,str) and work in s["work_types"]:
            checks.append(("consistent_work","Primary work included in components",work in components,
                           "Include the work selected for scrutiny.","3.1"))
        checks.extend([
       ("share","Funding share limit",None if requested is None or cost is None or cost<=0 else 0<=requested<=ceiling(s,cost),"Requested funding must not exceed the lower of the scheme ceiling and percentage of eligible cost.","4.2"),
       ("balance","Project cost coverage / no overclaim",None if requested is None or cost is None or other is None or cost<=0 else requested>=0 and other>=0 and requested+other==cost,"Requested scheme contribution plus other verified contributions must equal eligible project cost. Distinct expenditure requires manual review.","4.2")])
    if bool(s.get("references")):
        checks=[(*checks[0][:3],"Check against the mapped work list.",s["references"]["work"])]
        components=answers.get("proposed_components")
        work=answers.get("work")
        if isinstance(components,list) and components and isinstance(work,str) and work in s["work_types"]:
            checks.append(("consistent_work","Primary work included in components",work in components,
                           "Include the work selected for scrutiny.",s.get("work_clauses",{}).get(work,s["references"]["work"])))
        if s["id"]==namakku.PUBLIC:
            contribution=as_number(answers.get("public_contribution"))
            minimum=namakku.minimum(cost,answers.get("habitation"))
            meets=None if contribution is None or minimum is None else minimum<=contribution<=cost
            checks.append(("minimum","Minimum public contribution",meets,
                           f"Public contribution must be at least ₹{minimum:,} and within the estimate." if minimum else "Enter whole rupees.",
                           "D.v / F.1.i–ii"))
            covered=None if None in (requested,cost,contribution) else requested+contribution<=cost
            checks.append(("grant","NNT request within remaining cost",covered,
                           "Public funds and the NNT request cannot exceed the estimate.","F.6.i"))
            if covered and requested+contribution<cost:
                checks.append(("gap","Confirm funding for the balance",None,"Confirm uncovered costs.","F.6.i"))
        if s["id"]==namakku.PARTNER:
            pledge=as_number(answers.get("partner_funds"))
            checks.append(("capital","Partner covers project estimate",None if cost is None or pledge is None else pledge>=cost,
                           "The partner must cover the project cost.","G"))
        if any(r["field"]=="eligible_cost" for r in s["rules"]):
            checks.append(("request_cost","Requested assistance within eligible cost",
                           None if requested is None or cost is None else cost>0 and 0<=requested<=cost,
                           "Requested assistance must be nonnegative and cannot exceed eligible project cost.",
                           s["references"]["finance"]))
        if s.get("unit_assistance"):
            checks.append(("unit_limit","Assistance for one household",
                           None if requested is None or cost is None else 0<=requested<=min(cost,s["unit_assistance"]),
                           "Assistance cannot exceed the encoded per-household limit or eligible cost.",s["references"]["finance"]))
        if s["id"]=="MNRE-MSV":
            allocated=as_number(answers.get("allocated"))
            checks.extend([
                ("share","Public project limit",None if requested is None or cost is None else cost>0 and 0<=requested<=cost,"Assistance may not exceed public project cost.","7.3"),
                ("total","Village grant limit",None if allocated is None or requested is None else 0<=allocated and 0<=requested and allocated+requested<=s["ceiling"],"Total including existing allocations must fit the village grant.","7.1")])
    for id,label,ok,reason,ref in checks:
        if id=="permissible" and s["id"] in namakku.MODES and ok is False:
            rows.append(dict(rule_id=id,label=label,category="Compliance",status="review",
                             reason="Unmapped component. Check the complete positive and negative lists.",
                             clause=clause(s,ref)))
            continue
        rows.append({"rule_id":id,"label":label,"category":"Compliance" if id=="permissible" else "Financial","status":"pending" if ok is None else "pass" if ok else "fail","reason":"Information missing. "+reason if ok is None else reason,"clause":clause(s,ref)})
    counts={k:sum(r["status"]==k for r in rows) for k in ("pass","fail","pending","review")}
    status="non_compliant" if counts["fail"] else "incomplete" if counts["pending"] else "requires_review" if counts["review"] else "checks_passed"
    record={"id":str(uuid.uuid4()),"created_at":repo.now(),"scheme_id":s["id"],"scheme_name":s["name"],"scheme_version":s["version"],"guideline_title":s["guideline_title"],"source_type":s["source_type"],"officer":officer,"answers":answers,"evidence":evidence,"checks":rows,"counts":counts,"status":status,"disclaimer":"Automated checklist only; not a sanctioned decision. Evidence content is not independently verified."}
    record["rule_snapshot"]=s["rules"]
    record["guideline_clauses"]=s["clauses"]
    if bool(s.get("references")):
        record.update(source_url=s["source_url"],sha256=s["sha256"],expires=s["expires"])
        if record["status"]=="checks_passed":record["status"]="requires_review"
    repo.write_audit(record)
    return record


# Search terms aid discovery only. A provider role does not imply a second grant.
TERMS={
    "TNRD-Central-11":["pmay-g","pmay g","pmay","rural housing","housing","houses","new house","rural house","houseless","household toilet","household toilets"],
    "TNRD-Central-196":["sbm-g","swachh bharat mission","sanitation","toilet","toilets","waste"],
    "TNRD-Central-14":["jjm","drinking water","water supply","tap connections","குடிநீர்"],
    "TNRD-Central-12":["pmgsy","roads","road"],
    "TNRD-State-8":["roads","road","MGSMT"],
    "TNRD-State-269":["housing","houses","new house","rural house","houseless"],
    "TNRD-State-273":["house repair","housing"],
    "TNRD-State-4":["public assets","community contribution","nnt"],
    "TNRD-State-6":["new classroom","new classrooms","school buildings"],
    "TNRD-State-7":["school repair","school renovation","repair schools","restore government schools"],
    "TNRD-Central-17":["mplads","community assets"],
}

def classify(r):
    categories=["Union" if r.get("level") in ("Central","Union") or r["id"].startswith("MNRE-") else "State"]
    tags=TERMS.get(r["id"],[]).copy()
    if "mission" in r["name"].lower():
        categories.append("Mission")
    if "TWAD" in r.get("search_text",""):
        categories.append("Board")
        tags+=["TWAD","Tamil Nadu Water Supply and Drainage Board"]
    if r["id"]==namakku.PARTNER or (r.get("scheme") and "agency" in r["scheme"]["agency"].lower()):
        categories.append("Agency")
    if r["id"].startswith("GO-") and re.search(r"\b(?:grant fund|special fund|infrastructure fund)\b",r["summary"],re.I):
        categories.append("Special fund")
        tags+=["special fund"]
        for name in ["Capital Grant Fund","Operation Maintenance and Deficit Grant Fund","OMDGF"]:
            if name.lower() in r["summary"].lower():tags.append(name)
    return dict(r,categories=categories,tags=tags+categories)

def housing_component(objective):
    # Mentions of a mission, sanitation, waste or the number of houses served
    # do not establish a housing project.
    if phrases(objective, ["urban housing", "pmay-u", "pmay-urban", "staff housing"]):
        return False
    return bool(phrases(objective, [
        "pmay-g", "pmay g", "pradhan mantri awaas yojana", "housing",
        "new house", "new houses", "rural house", "rural houses", "houseless",
        "build houses", "construct houses", "household toilet","household toilets",
        "toilets for households", "toilets for rural households",
    ]))


def discover(plan,records):
    objective=" ".join(normalized(plan["objective"]).split())
    pool=[]
    for row in records:
        if row["status"]=="active":
            # Category browsing lists applicable sources without selecting work.
            r=classify(row)
            if objective in [normalized(category) for category in r["categories"]]:
                pool.append(dict({k:v for k,v in r.items() if k!="scheme"},
                                 summary=r["scheme"]["summary"],work_types=[]))
            continue
        if row["status"]!="needs_review":continue
        if row["id"]=="TNRD-State-4" and any(r["id"] in namakku.MODES for r in records):continue
        r=classify(row)
        if r["id"].startswith("TNRD-") or r.get("provenance_url") or "Special fund" in r["categories"]:
            pool.append(dict(r,work_types=[]))
    exact=[r for r in pool if normalized(r["name"])==objective]
    category_rows=[r for r in pool if objective in map(normalized,r["categories"])]
    hits=rank(objective,exact or category_rows or pool)
    leads=[dict({k:v for k,v in hit["scheme"].items() if k!="search_text"},matched=hit["matched"])
           for hit in hits if hit["matched"] or hit["score"]>=0.2]
    # The archival order mentions restoration but separate procedures apply.
    # Keep it outside the mapped grant calculations and convergence logic.
    rural_context=not plan.get("location") or plan["location"] in namakku.LOCATIONS
    if rural_context and phrases(objective, ["pond","ponds","oorani","ooranies","water body","water bodies","குளம்"]):
        partner=next((r for r in records if r["id"]==namakku.PARTNER and r["status"]=="active"
                      and r.get("sha256")==namakku.SHA256),None)
        if partner:
            leads.insert(0,dict(id=namakku.PARTNER,name="NNT · Water body restoration",
                categories=["State","Agency"],status="needs_review",url=namakku.URL+"#page=13",
                summary="G.2.v covers restoration of village ponds and other water bodies. For exclusive CSR restoration, check the separate orders cited on page 15. No funding estimate is available."))
    if "comparisons" in plan and not plan["comparisons"]:
        plan["strategy"]=("These listings need separate review. No checklist or funding estimate covers this objective."
                          if leads else "No matching route in the current repository. Describe the specific work or check the official directories.")
    plan["leads"]=leads
    plan["review_pairs"]=[]
    available={r["id"]:r for r in pool}
    housing="TNRD-Central-11"
    sanitation="TNRD-Central-196"
    if rural_context and housing_component(objective) and {housing,sanitation}<=available.keys() and any(r["id"] in (housing,sanitation) for r in leads):
        plan["review_pairs"].append(dict(schemes=[housing,sanitation],
            names=[available[k]["name"] for k in (housing,sanitation)],
            condition="For eligible PMAY-G households, check SBM-G assistance for toilet construction. Verify both programmes and exclude duplicate claims.",
            url="https://www.pib.gov.in/PressReleasePage.aspx?PRID=2288998&lang=1&reg=3"))
    from . import rural
    active={r["id"]:r for r in records if r["status"]=="active"}
    if rural_context and housing_component(objective) and {rural.HOUSING,rural.WATER}<=active.keys():
        water=active[rural.WATER]
        plan["review_pairs"].append(dict(schemes=[rural.HOUSING,rural.WATER],
            names=[active[rural.HOUSING]["name"],water["name"]],
            condition="JJM 2.0 § 3.3.6.A.vii permits tap connections to PMAY-G houses from an existing village distribution network. It does not permit a new distribution network for this purpose. Verify each household and separate housing and water costs.",
            url=water["url"]+"#page=135"))
    return plan
