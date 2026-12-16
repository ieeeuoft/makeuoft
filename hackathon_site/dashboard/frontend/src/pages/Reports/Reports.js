import React from "react";
import { Link } from "react-router-dom";
import Button from "@material-ui/core/Button";
import InsertChartOutlined from "@material-ui/icons/InsertChartOutlined";
import styles from "./Reports.module.scss";
import Header from "components/general/Header/Header";
import PageTitle from "components/general/PageTitle/PageTitle";
import EmptyState from "components/general/EmptyState/EmptyState";

const Reports = () => {
    return (
        <>
            <Header />
            <div className={styles.reports}>
                <PageTitle title="Reports" />
                <EmptyState
                    icon={<InsertChartOutlined />}
                    title="Reports are coming soon"
                    actions={
                        <>
                            <Button
                                component={Link}
                                to="/orders"
                                color="primary"
                                variant="contained"
                            >
                                Go to orders
                            </Button>
                            <Button
                                component={Link}
                                to="/teams"
                                color="primary"
                                variant="outlined"
                            >
                                Go to teams
                            </Button>
                        </>
                    }
                >
                    Order and inventory reports will live here. Until then, track
                    hardware from the Orders and Teams pages.
                </EmptyState>
            </div>
        </>
    );
};

export default Reports;
