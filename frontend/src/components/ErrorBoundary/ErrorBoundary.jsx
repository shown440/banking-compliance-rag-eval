/**
 * Catches render-time errors and shows something useful.
 *
 * A class component because `componentDidCatch` has no hook equivalent —
 * this is one of the two remaining places React requires a class.
 *
 * The recovery action matters: without a reset, one bad render takes the
 * whole page down until a manual reload, which in a tool someone is
 * mid-investigation in means losing their place.
 */
import { Button, Result, Typography } from "antd";
import { Component } from "react";

import { env } from "@/shared/config/environment";

const { Paragraph, Text } = Typography;

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null, info: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    this.setState({ info });
    // Logged rather than swallowed. An error boundary that silently
    // renders a friendly message is how a bug survives to production.
    console.error("Render error caught by boundary:", error, info);
  }

  handleReset = () => {
    this.setState({ error: null, info: null });
    this.props.onReset?.();
  };

  render() {
    const { error, info } = this.state;
    const { children, title = "Something went wrong on this screen" } =
      this.props;

    if (!error) return children;

    return (
      <Result
        status="error"
        title={title}
        subTitle={
          <Paragraph className="!mb-0">
            <Text type="secondary">{error.message}</Text>
          </Paragraph>
        }
        extra={[
          <Button key="retry" type="primary" onClick={this.handleReset}>
            Try again
          </Button>,
          <Button key="reload" onClick={() => window.location.reload()}>
            Reload the page
          </Button>,
        ]}
      >
        {/* The stack is shown in development only. In production it would
            disclose module paths and internals to anyone who triggers an
            error, for no benefit to them. */}
        {env.isDev && info?.componentStack ? (
          <pre className="max-h-64 overflow-auto rounded-brand bg-soft p-4 text-xs text-slate">
            {info.componentStack}
          </pre>
        ) : null}
      </Result>
    );
  }
}

export default ErrorBoundary;
