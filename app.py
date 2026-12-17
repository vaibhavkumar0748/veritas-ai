import streamlit as st
import re
from datetime import datetime
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer
)
from reportlab.lib.styles import getSampleStyleSheet

from evidence_engine import search_evidence


# PAGE SETTINGS
st.set_page_config(
    page_title="VERITAS AI",
    page_icon="🔎",
    layout="wide"
)


# DESIGN
st.markdown("""
<style>
.stApp {
    background: #071329;
    color: white;
}

h1, h2, h3, p, label {
    color: #eef4ff;
}

.subtitle {
    color: #a8b8d8;
    font-size: 18px;
}

div[data-testid="stMetric"] {
    background: #102344;
    padding: 15px;
    border-radius: 12px;
    border: 1px solid #29466d;
}

.stButton button {
    border-radius: 9px;
    font-weight: bold;
}

</style>
""", unsafe_allow_html=True)


# SESSION STORAGE
if "history" not in st.session_state:
    st.session_state.history = []

if "latest_results" not in st.session_state:
    st.session_state.latest_results = []


# HEADER
st.title("🔎 VERITAS AI")

st.markdown(
    '<div class="subtitle">'
    "Don't just trust AI. Understand it."
    "</div>",
    unsafe_allow_html=True
)

st.write(
    "An AI evidence exploration platform. "
    "Extract claims and discover relevant sources."
)

st.divider()


# CLAIM EXTRACTION
def extract_claims(text):
    sentences = re.split(
        r'(?<=[.!?])\s+|\n+',
        text.strip()
    )

    claims = []

    for sentence in sentences:
        sentence = sentence.strip()

        if len(sentence.split()) >= 4:
            if sentence not in claims:
                claims.append(sentence)

    return claims[:8]


# PDF GENERATION
def create_pdf(results):
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4
    )

    styles = getSampleStyleSheet()
    story = []

    story.append(
        Paragraph("VERITAS AI - Evidence Report",
                  styles["Title"])
    )

    story.append(Spacer(1, 15))

    story.append(
        Paragraph(
            "Generated: " +
            datetime.now().strftime("%d-%m-%Y %H:%M"),
            styles["Normal"]
        )
    )

    story.append(Spacer(1, 20))

    for index, result in enumerate(results, 1):

        story.append(
            Paragraph(
                f"Claim {index}",
                styles["Heading2"]
            )
        )

        story.append(
            Paragraph(
                result["claim"],
                styles["BodyText"]
            )
        )

        story.append(Spacer(1, 8))

        story.append(
            Paragraph(
                "Status: " + result["status"],
                styles["Normal"]
            )
        )

        for item in result["evidence"]:

            story.append(
                Paragraph(
                    item["source"] + ": " + item["title"],
                    styles["Heading3"]
                )
            )

            story.append(
                Paragraph(
                    item["snippet"][:700],
                    styles["BodyText"]
                )
            )

            story.append(
                Paragraph(
                    "Relevance estimate: "
                    + str(item["relevance"]) + "%",
                    styles["Normal"]
                )
            )

            story.append(Spacer(1, 10))

        story.append(Spacer(1, 15))

    story.append(
        Paragraph(
            "Disclaimer: Retrieved evidence and text "
            "overlap do not establish whether a claim "
            "is true or false. Check original sources.",
            styles["Italic"]
        )
    )

    document.build(story)

    buffer.seek(0)
    return buffer.getvalue()


# INPUT
st.subheader("Analyze an AI-generated answer")

user_text = st.text_area(
    "Paste your answer",
    height=180,
    placeholder="Paste an AI-generated answer here..."
)

analyze = st.button(
    "🔍 Analyze Answer",
    type="primary",
    use_container_width=True
)


# ANALYSIS
if analyze:

    if not user_text.strip():
        st.warning("Please enter some text.")

    else:

        claims = extract_claims(user_text)

        if not claims:
            st.warning("No suitable claims found.")

        else:

            results = []

            progress = st.progress(0)

            for index, claim in enumerate(claims):

                result = search_evidence(claim)
                results.append(result)

                progress.progress(
                    (index + 1) / len(claims)
                )

            st.session_state.latest_results = results

            st.session_state.history.append({
                "time": datetime.now().strftime(
                    "%d-%m-%Y %H:%M"
                ),
                "input": user_text,
                "results": results
            })

            st.success("Evidence search completed!")


# RESULTS
results = st.session_state.latest_results

if results:

    st.divider()
    st.header("📊 Analysis Dashboard")

    total_claims = len(results)

    retrieved = sum(
        1 for result in results
        if result["evidence"]
    )

    total_sources = sum(
        len(result["evidence"])
        for result in results
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Claims", total_claims)
    col2.metric("Claims with Evidence", retrieved)
    col3.metric("Sources Retrieved", total_sources)

    st.divider()
    st.header("Claim-wise Evidence")

    for index, result in enumerate(results, 1):

        with st.expander(
            f"Claim {index}: {result['claim'][:65]}",
            expanded=True
        ):

            st.write(result["claim"])

            if result["evidence"]:

                st.info(
                    "Evidence retrieved. "
                    "This is not a truth verdict."
                )

                for item in result["evidence"]:

                    st.markdown(
                        f"**{item['source']} — {item['title']}**"
                    )

                    st.write(item["snippet"])

                    st.caption(
                        "Text relevance estimate: "
                        f"{item['relevance']}%"
                    )

                    st.markdown(
                        f"[Open original source]({item['url']})"
                    )

                    st.divider()

            else:

                st.warning(
                    "Insufficient evidence retrieved. "
                    "This does not mean the claim is false."
                )

            for error in result.get("errors", []):
                st.caption(error)


    # PDF DOWNLOAD
    st.divider()
    st.subheader("📄 Download Report")

    pdf_data = create_pdf(results)

    st.download_button(
        label="Download PDF Report",
        data=pdf_data,
        file_name="veritas_ai_report.pdf",
        mime="application/pdf",
        use_container_width=True
    )


# HISTORY
st.divider()
st.header("📚 Analysis History")

if not st.session_state.history:

    st.caption("No analysis history yet.")

else:

    for index, item in enumerate(
        reversed(st.session_state.history), 1
    ):

        with st.expander(
            f"Analysis {index} — {item['time']}"
        ):

            st.write(item["input"])

            st.write(
                "Claims extracted: "
                + str(len(item["results"]))
            )

    if st.button("Clear History"):

        st.session_state.history = []
        st.session_state.latest_results = []

        st.rerun()


# FOOTER
st.divider()

st.caption(
    "VERITAS AI | Educational AI Research Project"
)

st.caption(
    "Evidence retrieval prototype. "
    "Relevance scores measure text overlap, "
    "not factual confidence."
)