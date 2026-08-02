from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from scholarmind.graph.normalizer import (
    clean_entity_label,
    make_graph_edge_id,
    make_graph_node_id,
    normalize_graph_label,
)
from scholarmind.graph.schemas import (
    GraphEdge,
    GraphEvidence,
    GraphNode,
    GraphNodeType,
    GraphRelationType,
    PaperGraph,
)
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection


@dataclass(frozen=True)
class SentenceMention:
    label: str
    node_type: GraphNodeType
    start: int


class HeuristicGraphExtractor:
    _SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
    _ENTITY_TOKEN = r"(?:[A-Z][A-Za-z0-9+\-]*|[A-Z]{2,}[A-Za-z0-9+\-]*|[A-Za-z]+-\d+)"
    _ENTITY_PHRASE = rf"{_ENTITY_TOKEN}(?:\s+{_ENTITY_TOKEN}){{0,4}}"

    # short phrase: max 2 uppercase tokens (e.g. "GLUE", "SQuAD", "Penn Treebank")
    _DATASET_CORE = r"(?:[A-Z][A-Za-z0-9+\-]*(?:\s+[A-Z][A-Za-z0-9+\-]*){0,2})"

    _IGNORED_SECTION_KEYWORDS = ("reference", "bibliograph", "appendix")

    _GENERIC_LABELS = {
        "our method",
        "our model",
        "the method",
        "the model",
        "a method",
        "a model",
        "this method",
        "this model",
        "baseline",
        "baseline model",
        "state of the art",
        "sota",
        "system",
        "approach",
        "method",
        "model",
        "framework",
        "algorithm",
        "pipeline",
        "network",
        "task",
        "dataset",
        "benchmark",
        "corpus",
        "metric",
        "module",
        "layer",
        "block",
        "component",
    }

    _METRIC_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("Accuracy", re.compile(r"\baccuracy\b", re.IGNORECASE)),
        ("Precision", re.compile(r"\bprecision\b", re.IGNORECASE)),
        ("Recall", re.compile(r"\brecall\b", re.IGNORECASE)),
        ("F1", re.compile(r"\bf1(?:-score)?\b", re.IGNORECASE)),
        ("BLEU", re.compile(r"\bbleu\b", re.IGNORECASE)),
        ("ROUGE", re.compile(r"\brouge(?:-\d|-[a-z])?\b", re.IGNORECASE)),
        ("AUC", re.compile(r"\bauc\b", re.IGNORECASE)),
        ("Perplexity", re.compile(r"\bperplexity\b", re.IGNORECASE)),
        ("MSE", re.compile(r"\bmse\b", re.IGNORECASE)),
        ("RMSE", re.compile(r"\brmse\b", re.IGNORECASE)),
        ("MAE", re.compile(r"\bmae\b", re.IGNORECASE)),
        ("Exact Match", re.compile(r"\bexact match\b", re.IGNORECASE)),
        ("NDCG", re.compile(r"\bndcg\b", re.IGNORECASE)),
        ("Hit@K", re.compile(r"\bhit@\d+\b", re.IGNORECASE)),
    )

    _TASK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("Classification", re.compile(r"\bclassification\b", re.IGNORECASE)),
        ("Regression", re.compile(r"\bregression\b", re.IGNORECASE)),
        ("Question Answering", re.compile(r"\bquestion answering\b|\bqa\b", re.IGNORECASE)),
        ("Summarization", re.compile(r"\bsummari[sz]ation\b", re.IGNORECASE)),
        ("Machine Translation", re.compile(
            r"\bmachine translation\b|\btranslation\b", re.IGNORECASE
        )),
        ("Retrieval", re.compile(r"\bretrieval\b", re.IGNORECASE)),
        ("Recommendation", re.compile(r"\brecommendation\b", re.IGNORECASE)),
        ("Object Detection", re.compile(r"\bobject detection\b|\bdetection\b", re.IGNORECASE)),
        ("Segmentation", re.compile(r"\bsegmentation\b", re.IGNORECASE)),
        ("Named Entity Recognition", re.compile(
            r"\bnamed entity recognition\b|\bner\b", re.IGNORECASE
        )),
        ("Captioning", re.compile(r"\bcaptioning\b", re.IGNORECASE)),
        ("Forecasting", re.compile(r"\bforecasting\b", re.IGNORECASE)),
        ("Ranking", re.compile(r"\branking\b", re.IGNORECASE)),
        ("Text Generation", re.compile(r"\btext generation\b|\bgeneration\b", re.IGNORECASE)),
    )

    # Pattern 1: "GLUE benchmark" -> strip trailing dataset keyword, keep "GLUE"
    # Pattern 2: "benchmark GLUE" -> keep label after keyword
    # Pattern 3: "on the GLUE" -> only short uppercase-starting tokens, max 2
    _DATASET_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            rf"\b(?P<label>{_DATASET_CORE})\s+(?:dataset|benchmark|corpus)\b",
            re.IGNORECASE,
        ),
        re.compile(
            rf"\b(?:dataset|benchmark|corpus)\s+(?P<label>{_DATASET_CORE})\b",
            re.IGNORECASE,
        ),
        re.compile(
            rf"\b(?:train(?:ed)?\s+on|evaluate(?:d)?\s+on|tested\s+on)\s+(?:the\s+)?(?P<label>{_DATASET_CORE})\b",
            re.IGNORECASE,
        ),
    )

    _COMMON_MODEL_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"\bBERT\b"),
        re.compile(r"\bRoBERTa\b"),
        re.compile(r"\bGPT(?:-\d+(?:\.\d+)?)?\b"),
        re.compile(r"\bT5\b"),
        re.compile(r"\bLSTM\b"),
        re.compile(r"\bGRU\b"),
        re.compile(r"\bCNN\b"),
        re.compile(r"\bRNN\b"),
        re.compile(r"\bViT\b"),
        re.compile(r"\bResNet(?:-\d+)?\b"),
        re.compile(r"\bTransformer\b"),
        re.compile(r"\bLlama(?:-\d+(?:\.\d+)?)?(?:-[A-Za-z0-9]+)?\b"),
    )

    _MODEL_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(?P<label>(?:[A-Z][A-Za-z0-9+\-]*\s+){0,4}(?:Model|Network|Transformer|Encoder|Decoder|Architecture|Backbone))\b"
        ),
    )

    _METHOD_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(?P<label>(?:[A-Z][A-Za-z0-9+\-]*\s+){0,4}(?:Method|Algorithm|Framework|Pipeline|Approach|System))\b"
        ),
    )

    # component: capture noun phrases like "attention module" but avoid verb-led spans
    _COMPONENT_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(
            r"\b(?P<label>(?!(?:use|uses|using|is|are|was|were|has|have|had|we|our|this|the|a|an)\b)"
            r"[A-Za-z][A-Za-z0-9+\-]*(?:\s+[A-Za-z][A-Za-z0-9+\-]*){0,1}\s+"
            r"(?:module|layer|block|head|adapter|loss|embedding|backbone))\b",
            re.IGNORECASE,
        ),
    )

    # verbs/function-words that should not start a component label
    _COMPONENT_BAD_PREFIXES = {
        "use", "uses", "using", "bert", "the", "a", "an", "our", "this",
        "is", "are", "was", "were", "has", "have", "had",
        "we", "they", "it", "based", "with",
    }

    _USES_CUES = (" use ", " uses ", " using ", " based on ", " with ", " includes ", " employs ")
    _EVALUATION_CUES = (
        " evaluate ",
        " evaluates ",
        " evaluated ",
        " tested on ",
        " benchmark ",
        " benchmarked ",
        " experiments on ",
    )
    _IMPROVEMENT_CUES = (
        " improves ",
        " improved ",
        " outperforms ",
        " outperform ",
        " better than ",
        " surpasses ",
        " gain over ",
    )
    _COMPARISON_CUES = (" compared to ", " compared with ", " against ", " versus ", " vs. ")
    _PART_OF_CUES = (
        " part of ", " component of ", " module of ",
        " inside ", " within ", " consists of ",
    )
    _APPLIED_CUES = (" applied to ", " used for ", " designed for ", " for ")

    _RELATION_CONFIDENCE = {
        GraphRelationType.USES: 0.72,
        GraphRelationType.EVALUATED_ON: 0.82,
        GraphRelationType.MEASURED_BY: 0.76,
        GraphRelationType.IMPROVES: 0.70,
        GraphRelationType.COMPARED_TO: 0.70,
        GraphRelationType.PART_OF: 0.74,
        GraphRelationType.APPLIED_TO: 0.68,
    }

    def extract(self, parsed_paper: ParsedPaper) -> PaperGraph:
        node_map: dict[tuple[GraphNodeType, str], GraphNode] = {}
        edge_map: dict[str, GraphEdge] = {}

        for section in self._iter_sections(parsed_paper):
            for sentence in self._split_sentences(section.text):
                mentions = self._extract_mentions(sentence)
                if not mentions:
                    continue

                nodes = [
                    self._upsert_node(
                        node_map=node_map,
                        paper_id=parsed_paper.paper_id,
                        mention=mention,
                        section=section,
                        sentence=sentence,
                    )
                    for mention in mentions
                ]

                self._infer_relations(
                    edge_map=edge_map,
                    paper_id=parsed_paper.paper_id,
                    section=section,
                    sentence=sentence,
                    sentence_mentions=mentions,
                    sentence_nodes=nodes,
                )

        nodes = sorted(
            node_map.values(),
            key=lambda item: (item.node_type.value, item.normalized_label, item.node_id),
        )
        edges = sorted(
            edge_map.values(),
            key=lambda item: (
                item.relation_type.value,
                item.source_node_id,
                item.target_node_id,
                item.edge_id,
            ),
        )

        return PaperGraph(
            paper_id=parsed_paper.paper_id,
            nodes=nodes,
            edges=edges,
        )

    def _iter_sections(self, parsed_paper: ParsedPaper) -> list[ParsedSection]:
        sections = [
            section
            for section in parsed_paper.sections
            if section.text.strip()
            and not self._is_ignored_section(section.section_name)
        ]
        if sections:
            return sections

        return [
            ParsedSection(
                section_id="full-text",
                section_name="Full Text",
                section_index=0,
                text=parsed_paper.full_text,
                page_start=1,
                page_end=max(parsed_paper.num_pages, 1),
                confidence=1.0,
            )
        ]

    def _is_ignored_section(self, section_name: str) -> bool:
        lowered = section_name.casefold()
        return any(keyword in lowered for keyword in self._IGNORED_SECTION_KEYWORDS)

    def _split_sentences(self, text: str) -> list[str]:
        cleaned = text.strip()
        if not cleaned:
            return []
        parts = self._SENTENCE_SPLIT_RE.split(cleaned)
        return [part.strip() for part in parts if part.strip()]

    def _extract_mentions(self, sentence: str) -> list[SentenceMention]:
        mentions: list[SentenceMention] = []
        mentions.extend(self._extract_metric_mentions(sentence))
        mentions.extend(self._extract_task_mentions(sentence))
        mentions.extend(self._extract_dataset_mentions(sentence))
        mentions.extend(self._extract_model_mentions(sentence))
        mentions.extend(self._extract_method_mentions(sentence))
        mentions.extend(self._extract_component_mentions(sentence))
        return self._dedupe_mentions(mentions)

    def _extract_metric_mentions(self, sentence: str) -> list[SentenceMention]:
        mentions: list[SentenceMention] = []
        for canonical_label, pattern in self._METRIC_PATTERNS:
            for match in pattern.finditer(sentence):
                mentions.append(
                    SentenceMention(
                        label=canonical_label,
                        node_type=GraphNodeType.METRIC,
                        start=match.start(),
                    )
                )
        return mentions

    def _extract_task_mentions(self, sentence: str) -> list[SentenceMention]:
        mentions: list[SentenceMention] = []
        for canonical_label, pattern in self._TASK_PATTERNS:
            for match in pattern.finditer(sentence):
                mentions.append(
                    SentenceMention(
                        label=canonical_label,
                        node_type=GraphNodeType.TASK,
                        start=match.start(),
                    )
                )
        return mentions

    def _extract_dataset_mentions(self, sentence: str) -> list[SentenceMention]:
        mentions: list[SentenceMention] = []
        for pattern in self._DATASET_PATTERNS:
            for match in pattern.finditer(sentence):
                label = clean_entity_label(match.group("label"))
                if not self._is_valid_dataset_label(label):
                    continue
                mentions.append(
                    SentenceMention(
                        label=label,
                        node_type=GraphNodeType.DATASET,
                        start=match.start("label"),
                    )
                )
        return mentions

    def _extract_model_mentions(self, sentence: str) -> list[SentenceMention]:
        mentions: list[SentenceMention] = []

        for pattern in self._COMMON_MODEL_PATTERNS:
            for match in pattern.finditer(sentence):
                label = clean_entity_label(match.group(0))
                if self._is_generic_label(label):
                    continue
                mentions.append(
                    SentenceMention(
                        label=label,
                        node_type=GraphNodeType.MODEL,
                        start=match.start(),
                    )
                )

        for pattern in self._MODEL_PATTERNS:
            for match in pattern.finditer(sentence):
                label = clean_entity_label(match.group("label"))
                if self._is_generic_label(label):
                    continue
                mentions.append(
                    SentenceMention(
                        label=label,
                        node_type=GraphNodeType.MODEL,
                        start=match.start("label"),
                    )
                )

        return mentions

    def _extract_method_mentions(self, sentence: str) -> list[SentenceMention]:
        mentions: list[SentenceMention] = []
        for pattern in self._METHOD_PATTERNS:
            for match in pattern.finditer(sentence):
                label = clean_entity_label(match.group("label"))
                if self._is_generic_label(label):
                    continue
                mentions.append(
                    SentenceMention(
                        label=label,
                        node_type=GraphNodeType.METHOD,
                        start=match.start("label"),
                    )
                )
        return mentions

    def _extract_component_mentions(self, sentence: str) -> list[SentenceMention]:
        mentions: list[SentenceMention] = []
        for pattern in self._COMPONENT_PATTERNS:
            for match in pattern.finditer(sentence):
                label = clean_entity_label(match.group("label"))
                if self._is_generic_label(label):
                    continue
                # reject if first word is a bad prefix (verb / article / model name)
                first_word = label.split()[0].casefold() if label else ""
                if first_word in self._COMPONENT_BAD_PREFIXES:
                    continue
                mentions.append(
                    SentenceMention(
                        label=label,
                        node_type=GraphNodeType.COMPONENT,
                        start=match.start("label"),
                    )
                )
        return mentions

    def _dedupe_mentions(self, mentions: list[SentenceMention]) -> list[SentenceMention]:
        by_key: dict[tuple[GraphNodeType, str], SentenceMention] = {}
        for mention in sorted(
            mentions, key=lambda item: (item.start, item.node_type.value, item.label)
        ):
            normalized = normalize_graph_label(mention.label)
            key = (mention.node_type, normalized)
            existing = by_key.get(key)
            if existing is None or mention.start < existing.start:
                by_key[key] = mention
        return sorted(
            by_key.values(),
            key=lambda item: (item.start, item.node_type.value, item.label),
        )

    def _is_generic_label(self, label: str) -> bool:
        normalized = normalize_graph_label(label)
        return normalized in self._GENERIC_LABELS

    def _is_valid_dataset_label(self, label: str) -> bool:
        normalized = normalize_graph_label(label)
        if normalized in self._GENERIC_LABELS:
            return False

        blocked_words = {
            "method",
            "model",
            "approach",
            "framework",
            "algorithm",
            "pipeline",
            "system",
            "accuracy",
            "precision",
            "recall",
            "f1",
        }
        if normalized in blocked_words:
            return False

        if len(label) < 2:
            return False

        # reject if first char is lowercase (likely a verb/preposition capture)
        if label[0].islower():
            return False

        return True

    def _upsert_node(
        self,
        node_map: dict[tuple[GraphNodeType, str], GraphNode],
        paper_id: str,
        mention: SentenceMention,
        section: ParsedSection,
        sentence: str,
    ) -> GraphNode:
        normalized_label = normalize_graph_label(mention.label)
        key = (mention.node_type, normalized_label)
        evidence = self._make_evidence(section=section, sentence=sentence)

        if key not in node_map:
            node_map[key] = GraphNode(
                node_id=make_graph_node_id(
                    paper_id=paper_id,
                    node_type=mention.node_type,
                    label=mention.label,
                ),
                paper_id=paper_id,
                label=mention.label,
                normalized_label=normalized_label,
                node_type=mention.node_type,
                evidence=[evidence],
            )
            return node_map[key]

        self._append_evidence(node_map[key].evidence, evidence)
        return node_map[key]

    def _infer_relations(
        self,
        edge_map: dict[str, GraphEdge],
        paper_id: str,
        section: ParsedSection,
        sentence: str,
        sentence_mentions: list[SentenceMention],
        sentence_nodes: list[GraphNode],
    ) -> None:
        by_type: dict[GraphNodeType, list[GraphNode]] = defaultdict(list)
        for node in sentence_nodes:
            by_type[node.node_type].append(node)

        method_like = by_type[GraphNodeType.METHOD] + by_type[GraphNodeType.MODEL]
        datasets = by_type[GraphNodeType.DATASET]
        metrics = by_type[GraphNodeType.METRIC]
        tasks = by_type[GraphNodeType.TASK]
        components = by_type[GraphNodeType.COMPONENT]

        lowered = f" {sentence.casefold()} "
        evidence = self._make_evidence(section=section, sentence=sentence)

        if datasets and method_like and self._contains_any(lowered, self._EVALUATION_CUES):
            for source in method_like:
                for target in datasets:
                    self._upsert_edge(
                        edge_map=edge_map,
                        paper_id=paper_id,
                        relation_type=GraphRelationType.EVALUATED_ON,
                        source_node=source,
                        target_node=target,
                        evidence=evidence,
                    )

        if components and method_like and self._contains_any(lowered, self._USES_CUES):
            for source in method_like:
                for target in components:
                    self._upsert_edge(
                        edge_map=edge_map,
                        paper_id=paper_id,
                        relation_type=GraphRelationType.USES,
                        source_node=source,
                        target_node=target,
                        evidence=evidence,
                    )

        if metrics and (method_like or tasks):
            sources = method_like if method_like else tasks
            for source in sources:
                for target in metrics:
                    self._upsert_edge(
                        edge_map=edge_map,
                        paper_id=paper_id,
                        relation_type=GraphRelationType.MEASURED_BY,
                        source_node=source,
                        target_node=target,
                        evidence=evidence,
                    )

        if components and method_like and self._contains_any(lowered, self._PART_OF_CUES):
            for source in components:
                for target in method_like:
                    self._upsert_edge(
                        edge_map=edge_map,
                        paper_id=paper_id,
                        relation_type=GraphRelationType.PART_OF,
                        source_node=source,
                        target_node=target,
                        evidence=evidence,
                    )

        if tasks and method_like and self._contains_any(lowered, self._APPLIED_CUES):
            for source in method_like:
                for target in tasks:
                    self._upsert_edge(
                        edge_map=edge_map,
                        paper_id=paper_id,
                        relation_type=GraphRelationType.APPLIED_TO,
                        source_node=source,
                        target_node=target,
                        evidence=evidence,
                    )

        ordered_method_like = self._ordered_nodes_by_mention(
            sentence_mentions=sentence_mentions,
            sentence_nodes=method_like,
        )

        if len(ordered_method_like) >= 2 and self._contains_any(lowered, self._IMPROVEMENT_CUES):
            source = ordered_method_like[0]
            for target in ordered_method_like[1:]:
                self._upsert_edge(
                    edge_map=edge_map,
                    paper_id=paper_id,
                    relation_type=GraphRelationType.IMPROVES,
                    source_node=source,
                    target_node=target,
                    evidence=evidence,
                )

        if len(ordered_method_like) >= 2 and self._contains_any(lowered, self._COMPARISON_CUES):
            source = ordered_method_like[0]
            for target in ordered_method_like[1:]:
                self._upsert_edge(
                    edge_map=edge_map,
                    paper_id=paper_id,
                    relation_type=GraphRelationType.COMPARED_TO,
                    source_node=source,
                    target_node=target,
                    evidence=evidence,
                )

    def _ordered_nodes_by_mention(
        self,
        sentence_mentions: list[SentenceMention],
        sentence_nodes: list[GraphNode],
    ) -> list[GraphNode]:
        start_by_key: dict[tuple[GraphNodeType, str], int] = {}
        for mention in sentence_mentions:
            key = (mention.node_type, normalize_graph_label(mention.label))
            start_by_key.setdefault(key, mention.start)

        return sorted(
            sentence_nodes,
            key=lambda node: (
                start_by_key.get((node.node_type, node.normalized_label), 10**9),
                node.node_type.value,
                node.normalized_label,
            ),
        )

    def _upsert_edge(
        self,
        edge_map: dict[str, GraphEdge],
        paper_id: str,
        relation_type: GraphRelationType,
        source_node: GraphNode,
        target_node: GraphNode,
        evidence: GraphEvidence,
    ) -> None:
        if source_node.node_id == target_node.node_id:
            return

        edge_id = make_graph_edge_id(
            paper_id=paper_id,
            relation_type=relation_type,
            source_node_id=source_node.node_id,
            target_node_id=target_node.node_id,
        )

        if edge_id not in edge_map:
            edge_map[edge_id] = GraphEdge(
                edge_id=edge_id,
                paper_id=paper_id,
                source_node_id=source_node.node_id,
                target_node_id=target_node.node_id,
                relation_type=relation_type,
                evidence=[evidence],
                confidence=self._RELATION_CONFIDENCE[relation_type],
            )
            return

        self._append_evidence(edge_map[edge_id].evidence, evidence)

    def _make_evidence(self, section: ParsedSection, sentence: str) -> GraphEvidence:
        return GraphEvidence(
            section_name=section.section_name,
            page_number=section.page_start,
            supporting_chunk_ids=[],
            evidence_text=sentence,
        )

    def _append_evidence(
        self,
        evidence_list: list[GraphEvidence],
        evidence: GraphEvidence,
    ) -> None:
        key = (
            evidence.section_name,
            evidence.page_number,
            evidence.evidence_text,
            tuple(evidence.supporting_chunk_ids),
        )
        existing_keys = {
            (
                item.section_name,
                item.page_number,
                item.evidence_text,
                tuple(item.supporting_chunk_ids),
            )
            for item in evidence_list
        }
        if key not in existing_keys:
            evidence_list.append(evidence)

    def _contains_any(self, sentence: str, cues: tuple[str, ...]) -> bool:
        return any(cue in sentence for cue in cues)






