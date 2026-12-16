import React, { useEffect } from "react";
import Header from "components/general/Header/Header";
import Typography from "@material-ui/core/Typography";
import { Divider, Drawer, Hidden } from "@material-ui/core";
import OrdersSearch from "components/orders/OrdersSearch/OrdersSearch";
import OrdersFilterButton from "components/orders/OrdersFilterButton/OrdersFilterButton";
import OrdersCount from "components/orders/OrdersCount/OrdersCount";
import OrdersFilter from "components/orders/OrdersFilter/OrderFilter";
import OrderLockButton from "components/orders/OrderLockButton/OrderLockButton";
import CloseIcon from "@material-ui/icons/Close";
import IconButton from "@material-ui/core/IconButton";
import styles from "./Orders.module.scss";
import PageTitle from "components/general/PageTitle/PageTitle";
import { useDispatch, useSelector } from "react-redux";
import {
    adminOrderSelectors,
    getOrderStatusCounts,
    getOrdersWithFilters,
} from "slices/order/adminOrderSlice";
import { fetchLockStatus } from "slices/hardware/orderLockSlice";
import { OrdersTable } from "components/orders/OrdersTable/OrdersTable";

const Orders = () => {
    const dispatch = useDispatch();
    const allOrders = useSelector(adminOrderSelectors.selectAll);
    const [mobileOpen, setMobileOpen] = React.useState(false);
    const toggleFilter = () => {
        setMobileOpen(!mobileOpen);
    };

    useEffect(() => {
        // dispatch(clearFilters()); // Filter Bug Fix
        dispatch(getOrderStatusCounts()); // Filter Bug Fix
        dispatch(getOrdersWithFilters());
        dispatch(fetchLockStatus());
    }, [dispatch]);

    return (
        <>
            <Header />
            <Drawer
                classes={{ paper: styles.ordersFilterDrawer }}
                open={mobileOpen}
                onClose={toggleFilter}
            >
                <div className={styles.ordersFilterDrawerTop}>
                    <Typography variant="h2">Filters</Typography>
                    <IconButton
                        color="inherit"
                        aria-label="Close filters"
                        onClick={toggleFilter}
                    >
                        <CloseIcon />
                    </IconButton>
                </div>
                <OrdersFilter />
            </Drawer>
            <div className={styles.orders}>
                <PageTitle title="Orders">
                    <div className={styles.ordersBodyToolbar}>
                        <OrdersSearch />
                        <Divider
                            orientation="vertical"
                            className={styles.ordersBodyToolbarDivider}
                            data-testid="ordersCountDivider"
                            flexItem
                        />
                        <div className={styles.ordersBodyToolbarDiv}>
                            <Hidden implementation="css" mdUp>
                                <OrdersFilterButton handleSubmit={toggleFilter} />
                            </Hidden>
                            <OrdersCount />
                            <OrderLockButton />
                        </div>
                    </div>
                </PageTitle>
                <div className={styles.ordersLayout}>
                    <aside className={styles.ordersSidebar}>
                        <OrdersFilter />
                    </aside>
                    <div className={styles.ordersMain}>
                        <OrdersTable ordersData={allOrders} />
                    </div>
                </div>
            </div>
        </>
    );
};

export default Orders;
