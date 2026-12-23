/**
 * A consistent page title, description and action area.
 *
 * The description is required rather than optional, on purpose: every
 * screen in this application should say what it is for and — where
 * relevant — what the number on it means. A dashboard of unexplained
 * metrics is the failure mode this whole project argues against.
 *
 * প্রতিটা স্ক্রিনে ব্যাখ্যা বাধ্যতামূলক — ব্যাখ্যা ছাড়া সংখ্যার dashboard
 * ঠিক সেই সমস্যাটাই, যেটার বিরুদ্ধে এই প্রজেক্ট দাঁড়িয়ে আছে।
 */
import { Typography } from "antd";

const { Title, Paragraph } = Typography;

/**
 * @param {Object} props
 * @param {string} props.title
 * @param {React.ReactNode} props.description
 * @param {React.ReactNode} [props.actions]
 * @param {React.ReactNode} [props.meta]
 */
export function PageHeader({ title, description, actions, meta }) {
  return (
    <header className="mb-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <Title level={3} className="!mb-1">
            {title}
          </Title>
          <Paragraph className="!mb-0 max-w-3xl text-slate">
            {description}
          </Paragraph>
          {meta ? <div className="mt-2">{meta}</div> : null}
        </div>
        {actions ? (
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {actions}
          </div>
        ) : null}
      </div>
    </header>
  );
}

export default PageHeader;
