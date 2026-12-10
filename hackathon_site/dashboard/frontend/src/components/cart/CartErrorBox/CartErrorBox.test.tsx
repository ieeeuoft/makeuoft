import React from "react";
import { makeStoreWithEntities, render } from "testing/utils";
import CartErrorBox from "./CartErrorBox";
import {
    mockCartItems,
    mockHardware,
    mockLargeTeam,
    mockTeam,
    mockValidTeam,
} from "testing/mockData";
import { CartItem } from "api/types";

describe("Cart Error Box displays correctly with the right information", () => {
    const makeCartStoreWithEntities = (
        error?: string | string[],
        cartItems?: CartItem[]
    ) => {
        return makeStoreWithEntities({
            cartState: {
                isLoading: false,
                error: error ?? null,
                fulfillmentError: null,
            },
            cartItems: cartItems ?? mockCartItems,
        });
    };

    it("Shows internal server error on API failure", async () => {
        const store = makeCartStoreWithEntities("An Internal server error occurred.");

        const { getByText } = render(<CartErrorBox />, {
            store,
        });

        getByText(/an internal server error occurred/i);
    });

    it("Shows item limit reached error on order submission failure", async () => {
        const store = makeCartStoreWithEntities([
            "Limit for Category Sensor is reached",
        ]);

        const { getByText } = render(<CartErrorBox />, {
            store,
        });

        getByText(/unable to submit your order because:/i);
        getByText(/limit for category sensor is reached/i);
    });

    it("Shows item limit reached error on order submission failure", async () => {
        const store = makeCartStoreWithEntities("Internal error has occurred", []);

        const { queryByText } = render(<CartErrorBox />, {
            store,
        });

        expect(queryByText(/internal error has occurred/i)).not.toBeInTheDocument();
    });

    it("Shows the correct message and title if team size is too small", async () => {
        const store = makeStoreWithEntities({
            hardware: mockHardware,
            cartItems: mockCartItems,
            team: { team: mockTeam },
        });

        const { queryByText } = render(<CartErrorBox />, {
            store,
        });

        expect(queryByText(/There are too few people/i)).toBeInTheDocument();
        expect(queryByText(/Team Size Too Small/i)).toBeInTheDocument();
    });

    it("Shows the correct message and title if team size is too large", async () => {
        const store = makeStoreWithEntities({
            hardware: mockHardware,
            cartItems: mockCartItems,
            team: { team: mockLargeTeam },
        });

        const { queryByText } = render(<CartErrorBox />, {
            store,
        });

        expect(queryByText(/There are too many people/i)).toBeInTheDocument();
        expect(queryByText(/Team Size Too Large/i)).toBeInTheDocument();
    });

    it("Shows the team size warning for a team of 2", async () => {
        const store = makeStoreWithEntities({
            hardware: mockHardware,
            cartItems: mockCartItems,
            team: {
                team: {
                    ...mockValidTeam,
                    profiles: mockValidTeam.profiles.slice(0, 2),
                },
            },
        });

        const { queryByText } = render(<CartErrorBox />, {
            store,
        });

        expect(queryByText(/Team Size Too Small/i)).toBeInTheDocument();
        expect(queryByText(/Teams must have 3 to 4 people/i)).toBeInTheDocument();
    });

    it("Does not show a team size warning for a team of 3", async () => {
        const store = makeStoreWithEntities({
            hardware: mockHardware,
            cartItems: mockCartItems,
            team: { team: mockValidTeam },
        });

        const { queryByText } = render(<CartErrorBox />, {
            store,
        });

        expect(mockValidTeam.profiles).toHaveLength(3);
        expect(queryByText(/Team Size Too/i)).not.toBeInTheDocument();
    });
});
