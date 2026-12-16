import React from "react";
import styles from "./CartSummary.module.scss";
import Container from "@material-ui/core/Container";
import Typography from "@material-ui/core/Typography";
import Button from "@material-ui/core/Button";
import TitledPaper from "components/general/TitledPaper/TitledPaper";
import { useDispatch, useSelector } from "react-redux";
import {
    cartTotalSelector,
    isLoadingSelector,
    submitOrder,
    subtotalCreditsSelector,
} from "slices/hardware/cartSlice";
import CircularProgress from "@material-ui/core/CircularProgress";
import { teamSelector, teamSizeSelector } from "slices/event/teamSlice";
import { isTestUserSelector } from "slices/users/userSlice";
import { projectDescriptionSelector } from "slices/event/teamSlice";
import { getCreditsUsedSelector } from "slices/order/orderSlice";
import {
    fetchLockStatus,
    isLoadingSelector as isLockLoadingSelector,
    ordersLockedSelector,
} from "slices/hardware/orderLockSlice";
import { AppDispatch } from "slices/store";
import { displaySnackbar } from "slices/ui/uiSlice";
import {
    hardwareSignOutEndDate,
    hardwareSignOutStartDate,
    maxTeamSize,
    minTeamSize,
    minProjectDescriptionLength,
} from "constants.js";

const CartSummary = () => {
    const isTestUser = useSelector(isTestUserSelector);
    const cartQuantity = useSelector(cartTotalSelector);
    const cartOrderLoading = useSelector(isLoadingSelector);
    const teamSize = useSelector(teamSizeSelector);
    const projectDescription = useSelector(projectDescriptionSelector);
    const subtotalCredits = useSelector(subtotalCreditsSelector);
    const creditsUsed = useSelector(getCreditsUsedSelector);
    const creditsAvailable = useSelector(teamSelector)?.credits;
    const ordersLocked = useSelector(ordersLockedSelector);
    const isLockLoading = useSelector(isLockLoadingSelector);
    const projectedCredits = creditsAvailable
        ? creditsAvailable - creditsUsed - subtotalCredits
        : 0;
    const teamSizeValid = teamSize >= minTeamSize && teamSize <= maxTeamSize;
    const dispatch = useDispatch<AppDispatch>();
    const onSubmit = async () => {
        if (cartQuantity > 0) {
            // Check lock status before submitting
            const lockStatus = await dispatch(fetchLockStatus()).unwrap();
            if (lockStatus.orders_locked) {
                dispatch(
                    displaySnackbar({
                        message: "Orders are currently locked! Refreshing page...",
                        options: {
                            variant: "error",
                        },
                    })
                );
                return;
            }
            dispatch(submitOrder());
        }
    };
    const currentDateTime = new Date();
    const isOutsideSignOutPeriod =
        currentDateTime < hardwareSignOutStartDate ||
        currentDateTime > hardwareSignOutEndDate;

    return (
        <TitledPaper title="Cart summary">
            <Container className={styles.qty}>
                <Typography variant="body2">Quantity</Typography>
                <Typography variant="body2" data-testid="cart-quantity-total">
                    {cartQuantity}
                </Typography>
            </Container>
            <Container className={styles.qty}>
                <Typography variant="body2">Subtotal</Typography>
                <Typography variant="body2" data-testid="subtotal-credits">
                    {subtotalCredits}
                </Typography>
            </Container>
            <Container className={`${styles.qty} ${styles.total}`}>
                <Typography variant="body2">Remaining credits</Typography>
                <Typography variant="body2" data-testid="subtotal-credits">
                    {projectedCredits}
                </Typography>
            </Container>
            <Typography variant="body2" className={styles.msg}>
                Your entire team's order is here. Ensure that you have the correct
                number of hardware items before submitting.
            </Typography>
            <Button
                color="primary"
                variant="contained"
                className={styles.btn}
                disabled={
                    cartQuantity === 0 ||
                    cartQuantity === 0 ||
                    cartOrderLoading ||
                    isLockLoading ||
                    !teamSizeValid ||
                    !projectDescription || // Checks if projectDescription is null, undefined, or an empty string
                    (projectDescription &&
                        projectDescription.length < minProjectDescriptionLength) ||
                    (!isTestUser && isOutsideSignOutPeriod) ||
                    (!isTestUser && ordersLocked) ||
                    projectedCredits < 0
                }
                onClick={onSubmit}
                disableElevation
                data-testid="submit-order-button"
            >
                {cartOrderLoading ? (
                    <CircularProgress size={20} data-testid="order-loading-icon" />
                ) : (
                    "Submit order"
                )}
            </Button>
        </TitledPaper>
    );
};

export default CartSummary;
