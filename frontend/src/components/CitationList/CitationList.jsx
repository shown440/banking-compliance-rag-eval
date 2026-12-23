/**
 * The citations an answer carries.
 *
 * In a compliance tool this list is the difference between a usable
 * answer and an unusable one. An uncited answer cannot be verified, and
 * an unverifiable answer is worse than no answer — because it still gets
 * acted upon.
 *
 * Each entry shows the quoted fragment, so a reader can check the claim
 * without leaving the page. That is the practical payoff of citing a
 * section and a page rather than just a document name.
 *
 * citation ছাড়া উত্তর যাচাই করা যায় না, আর যাচাই করা যায় না এমন উত্তর
 * কোনো উত্তর না থাকার চেয়েও খারাপ — কারণ সেটার উপর কাজ হয়ে যায়।
 */
import { FileTextOutlined } from "@ant-design/icons";
import { Empty, List, Typography } from "antd";

import { StatusTag } from "@/components/StatusTag/StatusTag";
import CopyText from "@/components/CopyText/CopyText";
import { formatCitation } from "@/utils/format";

const { Paragraph, Text } = Typography;

/**
 * @param {Object} props
 * @param {Array<Object>} props.citations
 * @param {(chunkId: string) => void} [props.onSelect]
 */
export function CitationList({ citations, onSelect }) {
  if (!citations || citations.length === 0) {
    return (
      <Empty
        image={Empty.PRESENTED_IMAGE_SIMPLE}
        description="No citations. An uncited answer cannot be verified, so the system treats this as an abstention."
      />
    );
  }

  return (
    <List
      size="small"
      dataSource={citations}
      rowKey={(citation) => citation.chunk_id}
      renderItem={(citation) => (
        <List.Item
          className={onSelect ? "cursor-pointer hover:bg-soft" : undefined}
          onClick={onSelect ? () => onSelect(citation.chunk_id) : undefined}
        >
          <List.Item.Meta
            avatar={<FileTextOutlined className="mt-1 text-brand" />}
            title={
              <div className="flex flex-wrap items-center gap-2">
                <StatusTag className="m-0 font-mono" tone="success">
                  {citation.marker}
                </StatusTag>
                <Text strong className="text-sm">
                  {formatCitation(citation)}
                </Text>
              </div>
            }
            description={
              <div className="space-y-1">
                {citation.quote ? (
                  <Paragraph
                    className="!mb-0 border-l-2 border-line pl-3 text-xs italic text-slate"
                    ellipsis={{ rows: 3, expandable: true, symbol: "more" }}
                  >
                    {citation.quote}
                  </Paragraph>
                ) : null}
                <CopyText value={citation.chunk_id} />
              </div>
            }
          />
        </List.Item>
      )}
    />
  );
}

export default CitationList;
