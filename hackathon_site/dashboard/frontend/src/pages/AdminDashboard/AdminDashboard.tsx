import React, { useEffect, useMemo } from "react";
import Typography from "@material-ui/core/Typography";
import Header from "components/general/Header/Header";
import OrderCard from "components/orders/OrderCard/OrderCard";
import { useDispatch, useSelector } from "react-redux";
import styles from "./AdminDashboard.module.scss";
import Grid from "@material-ui/core/Grid";
import Button from "@material-ui/core/Button";
import {
    adminOrderSelectors,
    getOrdersWithFilters,
    setFilters,
} from "slices/order/adminOrderSlice";
import { OrderFilters } from "api/types";
import { Link, useHistory } from "react-router-dom";
import ArrowForwardIcon from "@material-ui/icons/ArrowForward";
import PageTitle from "components/general/PageTitle/PageTitle";

const AdminDashboard = () => {
    const dispatch = useDispatch();
    const history = useHistory();
    const allOrders = useSelector(adminOrderSelectors.selectAll);
    const pendingFilter: OrderFilters = useMemo(
        () => ({
            status: ["Submitted", "Ready for Pickup"],
        }),
        []
    );
    useEffect(() => {
        dispatch(setFilters(pendingFilter));
        dispatch(getOrdersWithFilters());
    }, [dispatch, pendingFilter]);
    const numOrdersOnPage = 6;
    const pendingOrders = allOrders
        .slice(0, numOrdersOnPage)
        .filter((order) => ["Submitted", "Ready for Pickup"].includes(order.status));
    return (
        <>
            <Header />
            <div className={styles.dashboard}>
                <PageTitle title="Admin dashboard" />
                <section className={styles.section}>
                    <div className={styles.sectionHeader}>
                        <Typography variant="h2">Pending orders</Typography>
                        <Button
                            color="primary"
                            component={Link}
                            to="/orders"
                            endIcon={<ArrowForwardIcon />}
                        >
                            View all orders
                        </Button>
                    </div>
                    {pendingOrders.length === 0 ? (
                        <p className={styles.empty}>
                            No orders are waiting to be packed or picked up.
                        </p>
                    ) : (
                        <Grid
                            container
                            spacing={2}
                            direction="row"
                            justifyContent="flex-start"
                        >
                            {pendingOrders.map((order) => (
                                <Grid
                                    item
                                    xl={2}
                                    lg={4}
                                    sm={6}
                                    xs={12}
                                    key={order.id}
                                    onClick={() =>
                                        history.push(`/teams/${order.team_code}`)
                                    }
                                >
                                    <OrderCard
                                        teamCode={order.team_code}
                                        orderQuantity={order.items.length}
                                        time={order.updated_at}
                                        id={order.id}
                                        status={order.status}
                                        data-testid={`order-item-${order.id}`}
                                    />
                                </Grid>
                            ))}
                        </Grid>
                    )}
                </section>
            </div>
        </>
    );
};

export default AdminDashboard;
