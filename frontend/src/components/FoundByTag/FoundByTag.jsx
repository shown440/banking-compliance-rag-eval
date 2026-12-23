/**
 * Shows which retriever found a passage.
 *
 * The most informative single element in the Retrieval Lab. A passage
 * found by *both* retrievers is one the two methods agree on, which is
 * exactly what Reciprocal Rank Fusion is built to reward — and a passage
 * found only by the lexical retriever is usually an exact reference
 * (a circular number, a section id) that embeddings handled badly.
 *
 * That single distinction is the visual case for hybrid retrieval.
 *
 * কোন retriever passage-টা খুঁজে পেয়েছে — এটাই Retrieval Lab-এর সবচেয়ে
 * গুরুত্বপূর্ণ তথ্য। শুধু lexical যেগুলো পায়, সেগুলো সাধারণত exact
 * reference — আর সেটাই hybrid retrieval-এর পক্ষে যুক্তি।
 */
import { Tag, Tooltip } from "antd";

import { FOUND_BY_LABELS, foundByColour } from "@/utils/metrics";

const EXPLANATIONS = Object.freeze({
  both: "Found by the dense AND the lexical retriever. Agreement between two independent methods — this is what RRF rewards.",
  dense:
    "Found only by dense (semantic) retrieval. Typically a paraphrase the lexical retriever could not match.",
  sparse:
    "Found only by lexical retrieval. Typically an exact reference — a circular number or section id — that embeddings place near unrelated ones.",
  unknown: "Provenance unavailable.",
});

/**
 * @param {Object} props
 * @param {"both" | "dense" | "sparse" | "unknown"} props.foundBy
 * @param {number | null} [props.denseRank]
 * @param {number | null} [props.sparseRank]
 */
export function FoundByTag({ foundBy, denseRank = null, sparseRank = null }) {
  const ranks = [];
  if (denseRank) ranks.push(`dense #${denseRank}`);
  if (sparseRank) ranks.push(`lexical #${sparseRank}`);

  return (
    <Tooltip
      title={
        <span>
          {EXPLANATIONS[foundBy] ?? EXPLANATIONS.unknown}
          {ranks.length > 0 ? ` (${ranks.join(", ")})` : ""}
        </span>
      }
    >
      <Tag
        color={foundByColour(foundBy)}
        className="m-0 font-medium"
        aria-label={`Found by ${FOUND_BY_LABELS[foundBy] ?? foundBy}`}
      >
        {FOUND_BY_LABELS[foundBy] ?? foundBy}
      </Tag>
    </Tooltip>
  );
}

export default FoundByTag;
