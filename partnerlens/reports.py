"""Write short made-up quarterly reports for each partner as PDFs."""

import random

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from . import config, generate

# For each partner: one (what happened, what we did) pair per quarter of 2025.
STORIES = {
    "P01": [("Two cargo theft claims at European ports raised attritional losses.", "We added a security questionnaire for high-value cargo."),
            ("A hull fire on a coastal ferry was the largest single claim.", "We lowered our maximum line on older passenger vessels."),
            ("Claims were quiet and renewal rates rose by 4 percent.", "We hired a second marine claims handler."),
            ("Winter storms in the North Sea damaged several fishing vessels.", "We raised deductibles for small fishing fleets.")],
    "P02": [("Port congestion delayed cargo and led to spoilage claims.", "We tightened the wording on delay cover."),
            ("A grounding in a busy shipping strait produced a large salvage cost.", "We bought extra reinsurance for salvage."),
            ("War risk pricing rose sharply on Middle East routes.", "We paused new war risk business on two routes."),
            ("Cargo volumes were steady and claims were close to plan.", "We launched a new online quoting tool for brokers.")],
    "P03": [("A cloud provider outage caused several business interruption notifications.", "We introduced a longer waiting period for outage cover."),
            ("Phishing remained the main cause of claims for smaller insureds.", "We made multi-factor authentication a condition of cover."),
            ("Rates softened by 6 percent as competition increased.", "We declined more renewals where pricing fell below our floor."),
            ("A software supplier vulnerability led to precautionary notifications.", "We added a scanning service for all policyholders.")],
    "P04": [("Claims frequency was stable with no large events.", "We recruited an incident response lead."),
            ("A ransomware cluster hit several manufacturing clients and drove the loss ratio up.", "We stopped writing manufacturers without offline backups."),
            ("Recovery costs from the earlier ransomware events continued to develop.", "We increased case reserves on open ransomware files."),
            ("New data protection rules raised enquiries but not claims.", "We refreshed the policy wording on regulatory fines.")],
    "P05": [("Wildfire smoke damage produced many small claims in North America.", "We mapped every insured location against wildfire zones."),
            ("Hail in the central plains was the main driver of losses.", "We set a separate hail deductible."),
            ("The wind season was milder than expected.", "We grew the book with two new broker agreements."),
            ("Frozen pipe claims rose after an early cold spell.", "We began requiring temperature sensors in vacant buildings.")],
    "P06": [("River flooding affected a small number of commercial properties.", "We reduced flood limits in two postcode areas."),
            ("Claims were low and retention reached 91 percent.", "We extended our cover to light industrial units."),
            ("Subsidence notifications rose during a dry summer.", "We added a ground survey requirement for older buildings."),
            ("Storm damage to roofs was in line with seasonal expectations.", "We appointed a new loss adjuster panel.")],
    "P07": [("Heavy rainfall caused landslides near two insured hotels.", "We commissioned new catastrophe modelling for coastal sites."),
            ("Earthquake cover demand rose but losses were limited.", "We capped earthquake limits per location."),
            ("Hurricane losses hit coastal resorts and pushed claims above plan.", "We introduced a named windstorm deductible."),
            ("Repair cost inflation increased the value of open claims.", "We revised rebuild values across the portfolio.")],
    "P08": [("Legal costs on liability claims continued to rise.", "We added a litigation specialist to the claims team."),
            ("A small number of large injury awards affected older policy years.", "We strengthened reserves for bodily injury."),
            ("Construction liability was the most active class.", "We withdrew from high-rise scaffolding risks."),
            ("Claims reporting slowed, which we do not yet read as improvement.", "We started monthly reviews of late-reported claims.")],
    "P09": [("Product recall claims from a food supplier were the main event.", "We now ask for traceability records before quoting."),
            ("Professional liability claims were below expectations.", "We opened a new class for consulting firms."),
            ("A directors and officers notification is still being assessed.", "We referred the matter to external counsel."),
            ("Rate increases of 3 percent broadly matched claims inflation.", "We automated renewal reminders for brokers.")],
}


def file_name(partner_id, quarter):
    return f"{partner_id}_{quarter}.pdf"


def write_reports():
    """One page per partner per quarter of the latest year."""
    config.REPORT_DIR.mkdir(exist_ok=True)
    # The partner's own complete figures, before any data problems.
    rows = generate.clean_rows(random.Random(7))
    styles = getSampleStyleSheet()
    count = 0
    for pid, name, line, ccy, *_ in generate.PARTNERS:
        for q, (event, action) in enumerate(STORIES[pid], start=1):
            quarter = f"{config.LATEST_YEAR}-Q{q}"
            mine = [r for r in rows if r["partner_id"] == pid and r["quarter"] == quarter]
            premium = sum(r["gross_premium"] for r in mine)
            claims = sum(r["claims_incurred"] for r in mine)
            story = [
                Paragraph(f"{name}: quarterly report {quarter}", styles["Title"]),
                Paragraph("Synthetic document. The company and figures are invented.", styles["Italic"]),
                Spacer(1, 12),
                Paragraph("Results", styles["Heading2"]),
                Paragraph(f"{line} gross premium was {ccy} {premium:,.0f} and claims incurred "
                          f"were {ccy} {claims:,.0f}, a loss ratio of {claims / premium:.1%}.",
                          styles["BodyText"]),
                Paragraph("What happened", styles["Heading2"]),
                Paragraph(event, styles["BodyText"]),
                Paragraph("Actions taken", styles["Heading2"]),
                Paragraph(action, styles["BodyText"]),
            ]
            # invariant=1 keeps the file identical on every run, so Git stays quiet.
            SimpleDocTemplate(str(config.REPORT_DIR / file_name(pid, quarter)),
                              pagesize=A4, invariant=1).build(story)
            count += 1
    return count
