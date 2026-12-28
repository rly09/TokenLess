import { Layout } from "../components/layout.tsx";
import { PageHead } from "../components/parts.tsx";

export function NotFound() {
  return (
    <Layout path="/404" title="Page not found" description="This page does not exist." hidden>
      <PageHead title="This page does not exist">
        <p>
          The address may be old. Go to the <a href="/">start page</a> or to the{" "}
          <a href="/docs">documentation</a>.
        </p>
      </PageHead>
    </Layout>
  );
}
