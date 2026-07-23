from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.evaluation import EvaluationCase
from backend.app.schemas.evaluation import EvaluationCaseCreate

CASES = [
    EvaluationCaseCreate(
        source_document_id=2,
        input_text=(
            "In Taiwan, we are preparing multiple phases of 2nm fabs "
            "in both Hsinchu and Kaohsiung Science Parks."
        ),
        expected_company_id=1,
        expected_node_id=3,
        expected_signal_type="capacity_expansion",
        expected_sentiment="positive",
        expected_evidence_level="primary",
        expected_evidence_directness="direct",
        expected_salience="high",
        notes=(
            "The official TSMC annual report directly states that multiple "
            "phases of 2nm fabs are being prepared, indicating advanced-node "
            "capacity expansion."
        ),
    ),
    EvaluationCaseCreate(
        source_document_id=6,
        input_text=(
            "展望2026年，受惠於PCB廠商積極擴充產能，合計在手訂單約300億元，"
            "訂單能見度已達2028年，將陸續交付設備並依照客戶驗收進度認列營收；"
        ),
        expected_company_id=10,
        expected_node_id=10,
        expected_signal_type="demand_increase",
        expected_sentiment="positive",
        expected_evidence_level="secondary",
        expected_evidence_directness="direct",
        expected_salience="high",
        notes=(
            "定錨報告指出揚博受惠PCB廠商擴產，設備在手訂單約300億元"
            "且能見度達2028年，因此標註為PCB設備需求增加。"
        ),
    ),
    EvaluationCaseCreate(
        source_document_id=6,
        input_text=(
            "展望2026年，受惠於PCB廠商積極擴充產能，合計在手訂單約300億元，"
            "訂單能見度已達2028年，將陸續交付設備並依照客戶驗收進度認列營收；"
        ),
        expected_company_id=None,
        expected_node_id=7,
        expected_signal_type="capacity_expansion",
        expected_sentiment="positive",
        expected_evidence_level="secondary",
        expected_evidence_directness="direct",
        expected_salience="high",
        notes=(
            "原文明確指出未具名的PCB廠商正在擴充產能；因未指定個別"
            "公司，company_id留空，事件發生於PCB / CCL節點，並標註為"
            "capacity_expansion，而不是未被原文明示的capex_increase。"
        ),
    ),
    EvaluationCaseCreate(
        source_document_id=6,
        input_text=(
            "目前訂單能見度無虞，但面臨產能瓶頸，將透過租借廠房、"
            "委外代工......等方式擴充產能，若以2026Q1產能為基準，"
            "目標2026年底產能擴充至1.4~1.6倍，2027年底擴充至2.0~2.5倍。"
        ),
        expected_company_id=10,
        expected_node_id=10,
        expected_signal_type="capacity_constraint",
        expected_sentiment="mixed",
        expected_evidence_level="secondary",
        expected_evidence_directness="direct",
        expected_salience="high",
        notes=(
            "揚博的需求與訂單能見度強勁，但現有產能形成交付與擴產"
            "執行風險，因此產能瓶頸訊號標註為 mixed。"
        ),
    ),
    EvaluationCaseCreate(
        source_document_id=6,
        input_text=(
            "目前訂單能見度無虞，但面臨產能瓶頸，將透過租借廠房、"
            "委外代工......等方式擴充產能，若以2026Q1產能為基準，"
            "目標2026年底產能擴充至1.4~1.6倍，2027年底擴充至2.0~2.5倍。"
        ),
        expected_company_id=10,
        expected_node_id=10,
        expected_signal_type="capacity_expansion",
        expected_sentiment="positive",
        expected_evidence_level="secondary",
        expected_evidence_directness="direct",
        expected_salience="high",
        notes=(
            "定錨報告記載揚博將透過租廠與委外代工擴充產能，並列出"
            "2026與2027年底的具體產能目標，因此標註為產能擴張。"
        ),
    ),
]


def main() -> None:
    with SessionLocal() as db:
        for case in CASES:
            case_data = case.model_dump(mode="json")
            existing_case = db.scalar(
                select(EvaluationCase).where(
                    EvaluationCase.source_document_id == case.source_document_id,
                    EvaluationCase.input_text == case.input_text,
                    EvaluationCase.expected_company_id == case.expected_company_id,
                    EvaluationCase.expected_node_id == case.expected_node_id,
                    EvaluationCase.expected_signal_type
                    == case_data["expected_signal_type"],
                )
            )

            if existing_case is not None:
                print(f"Skipped existing evaluation case: {existing_case.id}")
                continue

            evaluation_case = EvaluationCase(**case_data)
            db.add(evaluation_case)
            db.flush()

            print(f"Created evaluation case: {evaluation_case.id}")

        db.commit()


if __name__ == "__main__":
    main()
