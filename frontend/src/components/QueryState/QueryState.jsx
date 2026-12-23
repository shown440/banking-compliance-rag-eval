/**
 * Renders the loading, error and empty states of a query, once.
 *
 * The CreditFlow standard requires every data view to handle all three.
 * Doing it by hand in each component produces three slightly different
 * spinners and one screen that forgets the empty case and renders an
 * blank panel with no explanation.
 *
 * Children are called as a function with the loaded data, so the success
 * branch cannot run with `undefined` — the type narrowing is structural
 * rather than a convention someone has to remember.
 *
 * loading / error / empty — তিনটা অবস্থাই এক জায়গায় সামলানো হয়। প্রতিটা
 * component-এ আলাদা লিখলে একটা না একটা ভুলে যাওয়া হয়।
 */
import { Alert, Button, Empty, Skeleton, Space } from "antd";

/**
 * @param {Object} props
 * @param {boolean} props.isPending
 * @param {boolean} props.isError
 * @param {unknown} [props.error]
 * @param {() => void} [props.onRetry]
 * @param {unknown} [props.data]
 * @param {boolean} [props.isEmpty]  Explicit emptiness test
 * @param {string} [props.emptyText]
 * @param {React.ReactNode} [props.emptyAction]
 * @param {number} [props.skeletonRows]
 * @param {(data: any) => React.ReactNode} props.children
 */
export function QueryState({
  isPending,
  isError,
  error,
  onRetry,
  data,
  isEmpty,
  emptyText = "Nothing here yet.",
  emptyAction,
  skeletonRows = 4,
  children,
}) {
  if (isPending) {
    return <Skeleton active paragraph={{ rows: skeletonRows }} title={false} />;
  }

  if (isError) {
    const message = error?.message ?? "The request failed.";
    const requestId = error?.requestId;
    return (
      <Alert
        type="error"
        showIcon
        message="Could not load this"
        description={
          <Space direction="vertical" size={4} className="w-full">
            <span>{message}</span>
            {/* The correlation id is shown because it is the only way a
                user can report a failure that an operator can then find
                in the server log. */}
            {requestId && requestId !== "-" ? (
              <span className="font-mono text-xs text-slate">
                request id: {requestId}
              </span>
            ) : null}
          </Space>
        }
        action={
          onRetry ? (
            <Button size="small" danger onClick={onRetry}>
              Retry
            </Button>
          ) : null
        }
      />
    );
  }

  // `??` on the `isEmpty` prop so an explicit `false` is respected, then
  // `||` for the structural checks. Chaining `??` between booleans would
  // only ever evaluate the first one, since `false` is not nullish.
  const nothingToShow =
    isEmpty ??
    (data === null ||
      data === undefined ||
      (Array.isArray(data) && data.length === 0));

  if (nothingToShow) {
    return (
      <Empty description={emptyText} image={Empty.PRESENTED_IMAGE_SIMPLE}>
        {emptyAction}
      </Empty>
    );
  }

  return children(data);
}

export default QueryState;
