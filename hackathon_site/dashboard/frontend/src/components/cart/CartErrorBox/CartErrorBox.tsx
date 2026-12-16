import React from "react";
import { useSelector } from "react-redux";
import {
    cartTotalSelector,
    errorSelector,
    subtotalCreditsSelector,
} from "slices/hardware/cartSlice";
import { teamSizeSelector, teamSelector } from "slices/event/teamSlice";
import { getCreditsUsedSelector } from "slices/order/orderSlice";
import { maxTeamSize, minTeamSize } from "constants.js";
import AlertBox from "components/general/AlertBox/AlertBox";
import { Link } from "@material-ui/core";
import { Link as RouterLink } from "react-router-dom";
import DateRestrictionAlert from "components/general/DateRestrictionAlert/DateRestrictionAlert";
import ProjectDescriptionAlert from "components/teamDetail/ProjectDescription/ProjectDescriptionAlert";

const CartErrorBox = () => {
    const cartQuantity = useSelector(cartTotalSelector);
    const orderSubmissionError = useSelector(errorSelector);
    const teamSize = useSelector(teamSizeSelector);
    const teamSizeTooLarge = teamSize > maxTeamSize;
    const teamSizeTooSmall = teamSize < minTeamSize;
    const errorMessage = teamSizeTooLarge ? "many" : teamSizeTooSmall ? "few" : "";
    const errorTitle = teamSizeTooLarge ? "Large" : teamSizeTooSmall ? "Small" : "";
    const subtotalCredits = useSelector(subtotalCreditsSelector);
    const creditsAvailable = useSelector(teamSelector)?.credits;
    const creditsUsed = useSelector(getCreditsUsedSelector);
    const projectedCredits = creditsAvailable
        ? creditsAvailable - creditsUsed - subtotalCredits
        : 0;

    return (
        <>
            <DateRestrictionAlert />
            <ProjectDescriptionAlert />
            {orderSubmissionError && cartQuantity > 0 && (
                <AlertBox
                    error={orderSubmissionError}
                    type="error"
                    title="Unable to submit your order because:"
                />
            )}
            {(teamSizeTooLarge || teamSizeTooSmall) && (
                <AlertBox
                    body={
                        <>
                            {`There are too ${errorMessage} people on your team to place an
                            order. We only allow teams between ${minTeamSize} to ${maxTeamSize}
                            people to checkout items. To join or leave a team please
                            go to your `}
                            <Link component={RouterLink} to="/" underline="always">
                                Dashboard
                            </Link>
                            {` and select "Edit team" on your team card.`}
                        </>
                    }
                    type="warning"
                    title={`Team Size Too ${errorTitle}!`}
                />
            )}
            {projectedCredits < 0 && (
                <AlertBox
                    body={
                        <>
                            {`You have exceeded your available credits. Please adjust your order.`}
                        </>
                    }
                    type="error"
                    title="Insufficient Credits"
                />
            )}
        </>
    );
};

export default CartErrorBox;
