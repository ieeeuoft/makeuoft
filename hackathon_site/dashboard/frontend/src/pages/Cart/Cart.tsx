import React, { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import styles from "./Cart.module.scss";
import Typography from "@material-ui/core/Typography";
import Grid from "@material-ui/core/Grid";
import Button from "@material-ui/core/Button";
import { Link } from "react-router-dom";
import LinearProgress from "@material-ui/core/LinearProgress";

import Header from "components/general/Header/Header";
import CartCard from "components/cart/CartCard/CartCard";
import CartSummary from "components/cart/CartSummary/CartSummary";
import AlertBox from "components/general/AlertBox/AlertBox";
import OrderLockAlert from "components/general/OrderLockAlert/OrderLockAlert";
import PageTitle from "components/general/PageTitle/PageTitle";
import {
    clearFilters,
    getHardwareWithFilters,
    isLoadingSelector as isHardwareLoadingSelector,
    selectHardwareByIds,
    setFilters,
} from "slices/hardware/hardwareSlice";
import { RootState } from "slices/store";
import { cartSelectors, cartTotalSelector } from "slices/hardware/cartSlice";
import { getCategories } from "slices/hardware/categorySlice";
import { fetchLockStatus } from "slices/hardware/orderLockSlice";
import CartErrorBox from "components/cart/CartErrorBox/CartErrorBox";
import { getCurrentTeam } from "slices/event/teamSlice";
import { getTeamOrders } from "slices/order/orderSlice";

const Cart = () => {
    const cartItems = useSelector(cartSelectors.selectAll);
    const cartQuantity = useSelector(cartTotalSelector);

    const dispatch = useDispatch();
    const hardware = useSelector((state: RootState) =>
        selectHardwareByIds(
            state,
            cartItems.map((item) => item.hardware_id)
        )
    );
    const isHardwareLoading = useSelector(isHardwareLoadingSelector);

    useEffect(() => {
        dispatch(getCurrentTeam());
        dispatch(getTeamOrders());
        dispatch(fetchLockStatus());
    }, [dispatch]);

    useEffect(() => {
        if (isHardwareLoading) return;

        // Fetch any hardware that may be missing
        const loadedHardware = new Set<number>();

        for (const h of hardware) {
            if (h !== undefined) loadedHardware.add(h.id);
        }

        const missingHardware = new Set<number>();

        for (const item of cartItems) {
            if (!loadedHardware.has(item.hardware_id)) {
                missingHardware.add(item.hardware_id);
            }
        }

        if (missingHardware.size > 0) {
            const hardware_ids = Array.from(missingHardware);
            dispatch(clearFilters());
            dispatch(setFilters({ hardware_ids }));
            dispatch(getHardwareWithFilters({ keepOld: true }));
            dispatch(getCategories());
        }
    }, [dispatch, hardware, isHardwareLoading, cartItems]);

    return (
        <>
            <Header />
            <div className={styles.cartPage}>
                <PageTitle title="Cart" />
                <AlertBox
                    type="warning"
                    title="Cart Checking"
                    error="Your cart is not shared with teammates. Please coordinate with your team to submit a single consolidated order and avoid ordering duplicate items."
                />
                <OrderLockAlert />
                <CartErrorBox />
                <Grid direction="row" spacing={4} className={styles.cart} container>
                    <Grid xs={12} md={7} item>
                        {isHardwareLoading ? (
                            <LinearProgress
                                className={styles.cartProgress}
                                data-testid="cart-linear-progress"
                            />
                        ) : cartQuantity === 0 ? (
                            <div className={styles.cartEmpty}>
                                <Typography variant="h3">No items in cart</Typography>
                                <Typography variant="body2">
                                    Add hardware from the inventory and it will show up
                                    here.
                                </Typography>
                                <Button
                                    component={Link}
                                    to="/inventory"
                                    color="primary"
                                    variant="outlined"
                                >
                                    Browse inventory
                                </Button>
                            </div>
                        ) : (
                            <div className={styles.cartList}>
                                {cartItems.map(({ hardware_id, quantity }) => (
                                    <CartCard
                                        key={hardware_id}
                                        hardware_id={hardware_id}
                                        quantity={quantity}
                                    />
                                ))}
                            </div>
                        )}
                    </Grid>
                    <Grid xs={12} md={5} item>
                        <CartSummary />
                    </Grid>
                </Grid>
            </div>
        </>
    );
};

export default Cart;
