/**
 * One retrieved passage, with its full provenance.
 *
 * Shows the citation, which retriever found it, each stage's score, and
 * how far reranking moved it. That last number is the honest test of
 * whether the cross-encoder earns its latency: if nothing ever moves,
 * reranking is cost without benefit, and this makes that visible rather
 * than leaving it to faith.
 *
 * rerank কতটা সরিয়েছে সেটাও দেখানো হয় — কিছুই না সরলে cross-encoder শুধু
 * দেরি যোগ করছে, আর সেটা চোখে পড়া উচিত।
 */
import { Card, Space, Tag, Tooltip, Typography } from "antd";

import { StatusTag } from "@/components/StatusTag/StatusTag";
import CopyText from "@/components/CopyText/CopyText";
import FoundByTag from "@/components/FoundByTag/FoundByTag";
import { env } from "@/shared/config/environment";
import { flatten, truncate } from "@/utils/format";

const { Paragraph, Text } = Typography;

/**
 * @param {Object} props
 * @param {number} props.marker       Position in the context, 1-based
 * @param {Object} props.passage      A `Retrieved` object from the API
 * @param {boolean} [props.isCited]   Did the answer actually cite it?
 * @param {boolean} [props.expanded]  Show the whole passage
 */
export function PassageCard({
  marker,
  passage,
  isCited = false,
  expanded = false,
}) {
  const { chunk } = passage;
  const text = flatten(chunk.text);
  const body = expanded ? text : truncate(text, env.table.chunkPreviewChars);

  const movement = passage.rank_movement;

  return (
    <Card
      size="small"
      className="shadow-soft"
      // A cited passage is outlined, so "what the model actually used" is
      // distinguishable at a glance from "what it was given".
      style={
        isCited ? { borderColor: env.brand.primary, borderWidth: 2 } : undefined
      }
      title={
        <div className="flex flex-wrap items-center gap-2">
          <Tag className="m-0 font-mono" color={isCited ? "green" : "default"}>
            C{marker}
          </Tag>
          <Text strong className="text-sm">
            {chunk.citation}
          </Text>
          {isCited ? (
            <StatusTag className="m-0" tone="success">
              cited
            </StatusTag>
          ) : null}
        </div>
      }
      extra={
        <FoundByTag
          foundBy={passage.found_by}
          denseRank={passage.dense_rank}
          sparseRank={passage.sparse_rank}
        />
      }
    >
      <Paragraph className="!mb-3 whitespace-pre-wrap text-sm leading-relaxed">
        {body}
      </Paragraph>

      <Space size={12} wrap className="text-xs text-slate">
        <CopyText value={chunk.chunk_id} label={chunk.chunk_id} />

        {passage.dense_score !== null && passage.dense_score !== undefined ? (
          <Tooltip title="Cosine similarity from the embedding model">
            <span className="font-mono">
              dense {passage.dense_score.toFixed(3)}
            </span>
          </Tooltip>
        ) : null}

        {passage.sparse_score !== null && passage.sparse_score !== undefined ? (
          <Tooltip title="Lexical relevance score (BM25 or Postgres ts_rank_cd). The scale is corpus-dependent, which is why fusion uses ranks rather than these scores.">
            <span className="font-mono">
              lexical {passage.sparse_score.toFixed(2)}
            </span>
          </Tooltip>
        ) : null}

        {passage.rrf_score !== null && passage.rrf_score !== undefined ? (
          <Tooltip title="Reciprocal Rank Fusion score: the sum of 1/(k + rank) across retrievers. Small by construction — it is a rank-based score, not a similarity.">
            <span className="font-mono">
              rrf {passage.rrf_score.toFixed(5)}
            </span>
          </Tooltip>
        ) : null}

        {passage.rerank_score !== null && passage.rerank_score !== undefined ? (
          <Tooltip title="Cross-encoder score, sigmoid-normalised to 0–1. This is what the abstention floor is compared against.">
            <span className="font-mono font-semibold">
              rerank {passage.rerank_score.toFixed(3)}
            </span>
          </Tooltip>
        ) : null}

        {Number.isFinite(movement) && movement !== 0 ? (
          <Tooltip title="How far reranking moved this passage. Negative means promoted. If this is always zero, the reranker is adding latency and nothing else.">
            <span
              className="font-mono"
              style={{
                color: movement < 0 ? env.status.success : env.status.warning,
              }}
            >
              {movement < 0 ? "▲" : "▼"} {Math.abs(movement)}
            </span>
          </Tooltip>
        ) : null}
      </Space>
    </Card>
  );
}

export default PassageCard;
