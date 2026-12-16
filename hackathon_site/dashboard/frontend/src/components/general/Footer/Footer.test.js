import React from "react";
import { render } from "@testing-library/react";
import "@testing-library/jest-dom/extend-expect";
import Footer from "./Footer";

describe("Footer", () => {
    test("renders", () => {
        const { asFragment } = render(<Footer />);
        expect(asFragment()).toMatchSnapshot();
    });

    test("credits the IEEE UofT student branch", () => {
        const { getByText } = render(<Footer />);

        expect(
            getByText("© 2020–2027 IEEE University of Toronto Student Branch")
        ).toBeInTheDocument();
        expect(getByText("Main site").closest("a")).toHaveAttribute(
            "href",
            "https://makeuoft.ca"
        );
    });
});
