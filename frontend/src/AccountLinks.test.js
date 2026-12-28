import { render, screen } from "@testing-library/react";
import AccountLinks, { ACCOUNT_PATHS } from "./mvp/AccountLinks";

test.each(ACCOUNT_PATHS)("%s shows a form", (path) => {
  render(<AccountLinks path={path} />);
  expect(screen.getAllByRole("button").length).toBeGreaterThan(0);
});
