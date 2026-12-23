/**
 * 404. Offers a route back rather than a dead end.
 */
import { Button, Result } from "antd";
import { Link } from "react-router-dom";

import { PATHS } from "@/config/application-paths";

export function NotFoundPage() {
  return (
    <Result
      status="404"
      title="Not found"
      subTitle="That page does not exist. It may have been a feature disabled by a flag in frontend/.env."
      extra={
        <Link to={PATHS.dashboard}>
          <Button type="primary">Back to the overview</Button>
        </Link>
      }
    />
  );
}

export default NotFoundPage;
