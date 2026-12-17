import streamlit as st
import re
from io import BytesIO
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from evidence_engine import search_evidence

st.set_page_config(
    page_title="VERITAS AI | Evidence Explorer",
    page_icon="🔎",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background-color: #0b1020;
    color: #f1f5f9;
}
.main-title {
    font-size: 43px;
    font-weight: 800;
    color: #60a5fa;
    text-align: center;
}
.subtitle {
    text-align: center;
    color: #94a3b8;
    font-size: 17px;
}
.claim-card {
    background: #151e32;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #263653;
    margin-bottom: 12px;
}
.small-text {
    color: #94a3b8;
    font-size: 13px;
}
</style>
""", unsafe_allow_html=True)


if "history" not in st.session_state:
    st.session_state.history = []

if "analysis" not in st.session_state:
    st.session_state.analysis = None


def extract_claims(text):
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())

    claims = []

    for sentence in sentences:
        sentence = sentence.strip()

        if len(sentence.split()) >= 3:
            claims.append(sentence)

    return claims[:10]


def create_pdf(analysis):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4
    y = height - 50

    def write_line(value):
        nonlocal y

        value = str(value).encode(
            "latin-1", "replace"
        ).decode("latin-1")

        words = value.split()
        line = ""

        for word in words:
            if len(line + " " + word) > 90:
                pdf.drawString(45, y, line)
                y -= 16
                line = word
            else:
                line = (line + " " + word).strip()

        if line:
            pdf.drawString(45, y, line)
            y -= 16

        if y < 60:
            pdf.showPage()
            y = height - 50

    pdf.setFont("Helvetica-Bold", 19)
    write_line("VERITAS AI - Evidence Report")

    pdf.setFont("Helvetica", 9)

    write_line(
        "Generated: " +
        datetime.now().strftime("%d-%m-%Y %H:%M")
    )

    write_line("")

    for index, item in enumerate(analysis, 1):

        write_line(f"CLAIM {index}: {item['claim']}")

        evidence = item["evidence"]

        write_line("RELATED EVIDENCE")

        for source in evidence.get("results", []):

            write_line("Source: " + source["source"])
            write_line("Title: " + source["title"])
            write_line("Information: " + source["snippet"][:350])
            write_line("URL: " + source["url"])
            write_line(
                "Relevance: " +
                str(source["relevance"]) + "%"
            )
            write_line("")

        write_line("PUBLISHED FACT CHECKS")

        for review in evidence.get("fact_checks", []):

            write_line("Publisher: " + review["publisher"])
            write_line("Rating: " + review["rating"])
            write_line("Title: " + review["title"])
            write_line("Review URL: " + review["url"])
            write_line("")

        write_line("----------------------------------------")

    write_line("")
    write_line("IMPORTANT DISCLAIMER")

    write_line(
        "Relevance is based on keyword overlap. "
        "It is not a truth score or proof of correctness."
    )

    write_line(
        "Published ratings belong to their original "
        "fact-check publishers, not VERITAS AI."
    )

    pdf.save()
    buffer.seek(0)

    return buffer


st.markdown(
    '<div class="main-title">VERITAS AI</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Don\'t just trust AI. Understand it.'
    '</div>',
    unsafe_allow_html=True
)

st.write("")

page = st.sidebar.radio(
    "Navigation",
    [
        "🔎 Evidence Explorer",
        "📊 Dashboard",
        "📜 Analysis History",
        "ℹ️ About VERITAS"
    ]
)

st.sidebar.markdown("---")
st.sidebar.caption("VERITAS AI Version 3.1")
st.sidebar.caption("Evidence discovery platform")


if page == "🔎 Evidence Explorer":

    st.header("Explore Evidence")

    st.write(
        "Paste an AI-generated answer or any statement "
        "to discover related evidence and published fact-checks."
    )

    user_text = st.text_area(
        "Enter your text",
        height=190,
        placeholder=(
            "Example: India became independent in 1947. "
            "The Earth revolves around the Sun."
        )
    )

    if st.button(
        "🔍 Analyze & Find Evidence",
        type="primary"
    ):

        if not user_text.strip():

            st.warning("Please enter some text first.")

        else:

            claims = extract_claims(user_text)

            if not claims:

                st.warning("No suitable claims were found.")

            else:

                analysis = []
                progress = st.progress(0)
                status = st.empty()

                for index, claim in enumerate(claims):

                    status.write(
                        f"Searching claim {index + 1} "
                        f"of {len(claims)}..."
                    )

                    evidence = search_evidence(claim)

                    analysis.append({
                        "claim": claim,
                        "evidence": evidence
                    })

                    progress.progress(
                        (index + 1) / len(claims)
                    )

                st.session_state.analysis = analysis

                st.session_state.history.append({
                    "date": datetime.now().strftime(
                        "%d-%m-%Y %H:%M"
                    ),
                    "claims": len(claims),
                    "analysis": analysis
                })

                status.success("Analysis completed!")

    if st.session_state.analysis:

        analysis = st.session_state.analysis

        total_claims = len(analysis)
        for item in analysis:
          item["evidence"].setdefault("results", [])
        claims_with_evidence = sum(
            1 for item in analysis
            if item["evidence"]["results"]
        )

        total_sources = sum(
            len(item["evidence"]["results"])
            for item in analysis
        )

        total_fact_checks = sum(
            len(item["evidence"].get("fact_checks", []))
            for item in analysis
        )

        st.divider()
        st.subheader("Analysis Overview")

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Claims", total_claims)
        col2.metric("Evidence Sources", total_sources)
        col3.metric("Published Fact Checks", total_fact_checks)

        st.divider()
        st.subheader("Claim-wise Analysis")

        for index, item in enumerate(analysis, 1):

            with st.expander(
                f"Claim {index}: {item['claim']}",
                expanded=True
            ):

                evidence = item["evidence"]

                st.markdown("### Related Evidence")

                results = evidence.get("results", [])

                if not results:

                    st.info("No related evidence retrieved.")

                else:

                    for source in results:

                        st.markdown(
                            f"**{source['title']}**"
                        )

                        st.caption(
                            f"{source['source']} | "
                            f"Keyword relevance: "
                            f"{source['relevance']}%"
                        )

                        st.write(source["snippet"])

                        if source["url"]:
                            st.markdown(
                                f"[Open Source]({source['url']})"
                            )

                        st.divider()

                st.markdown("### Published Fact Checks")

                fact_checks = evidence.get(
                    "fact_checks", []
                )

                if not fact_checks:

                    st.info(
                        "No published fact-check review "
                        "was retrieved for this claim. "
                        "This does not mean the claim is true."
                    )

                else:

                    for review in fact_checks:

                        st.markdown(
                            f"**{review['title'] or 'Fact-check review'}**"
                        )

                        st.write(
                            "Publisher:",
                            review["publisher"]
                        )

                        st.write(
                            "Original publisher rating:",
                            review["rating"]
                        )

                        if review["claimant"]:
                            st.write(
                                "Claimant:",
                                review["claimant"]
                            )

                        if review["review_date"]:
                            st.write(
                                "Review date:",
                                review["review_date"]
                            )

                        if review["url"]:
                            st.markdown(
                                f"[Read Original Fact Check]"
                                f"({review['url']})"
                            )

                        st.divider()

                st.caption(
                    "VERITAS AI does not independently "
                    "confirm the truth of a claim. "
                    "Publisher ratings are shown as reported "
                    "by their original publishers."
                )

        pdf_data = create_pdf(analysis)

        st.download_button(
            label="📥 Download Evidence Report (PDF)",
            data=pdf_data,
            file_name="veritas_evidence_report.pdf",
            mime="application/pdf"
        )


elif page == "📊 Dashboard":

    st.header("Project Dashboard")

    history = st.session_state.history

    total_analyses = len(history)

    total_claims = sum(
        item["claims"] for item in history
    )

    total_sources = sum(
        len(claim["evidence"]["results"])
        for item in history
        for claim in item["analysis"]
    )

    total_fact_checks = sum(
        len(claim["evidence"].get("fact_checks", []))
        for item in history
        for claim in item["analysis"]
    )

    col1, col2 = st.columns(2)

    col1.metric("Total Analyses", total_analyses)
    col2.metric("Claims Analyzed", total_claims)

    col3, col4 = st.columns(2)

    col3.metric("Sources Retrieved", total_sources)
    col4.metric("Published Fact Checks", total_fact_checks)

    st.info(
        "Dashboard statistics are based on this active session."
    )


elif page == "📜 Analysis History":

    st.header("Analysis History")

    history = st.session_state.history

    if not history:

        st.info("No analysis history available yet.")

    else:

        for index, item in enumerate(
            reversed(history), 1
        ):

            with st.expander(
                f"Analysis {index} | {item['date']}"
            ):

                st.write(
                    "Claims analyzed:",
                    item["claims"]
                )

                for claim in item["analysis"]:

                    st.write("•", claim["claim"])

        if st.button("Clear History"):

            st.session_state.history = []
            st.session_state.analysis = None

            st.rerun()


elif page == "ℹ️ About VERITAS":

    st.header("About VERITAS AI")

    st.write("""
    VERITAS AI is an evidence discovery platform.

    It helps users explore information behind AI-generated
    answers by extracting claims and searching for related
    information from external sources.
    """)

    st.subheader("Features")

    st.markdown("""
    - Automatic claim extraction
    - Wikipedia evidence search
    - Crossref research paper search
    - Published fact-check retrieval
    - Original publisher ratings
    - Source links
    - Downloadable PDF reports
    - Analysis dashboard
    - Session-based analysis history
    """)

    st.subheader("Technology Stack")

    st.write(
        "Python | Streamlit | Requests | "
        "Wikipedia API | Crossref API | Google Fact Check API"
    )

    st.info(
        "VERITAS AI discovers potentially relevant evidence "
        "and published fact-checks. It does not independently "
        "prove that a claim is true or false."
    )

    st.markdown("---")

    st.caption(
        "VERITAS AI | Don't just trust AI. Understand it."
    )