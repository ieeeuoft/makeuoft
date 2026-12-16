import React from "react";
import { Link } from "react-router-dom";
import Button from "@material-ui/core/Button";
import ExploreOffOutlined from "@material-ui/icons/ExploreOffOutlined";
import styles from "./NotFound.module.scss";
import Header from "components/general/Header/Header";
import PageTitle from "components/general/PageTitle/PageTitle";
import EmptyState from "components/general/EmptyState/EmptyState";
import { serverUrl } from "constants.js";

const NotFound = () => {
    return (
        <>
            <Header />
            <div className={styles.notFound}>
                <PageTitle eyebrow="Error 404" title="Page not found" />
                <EmptyState
                    icon={<ExploreOffOutlined />}
                    title="We couldn't find that page"
                    actions={
                        <>
                            <Button
                                component={Link}
                                to="/"
                                color="primary"
                                variant="contained"
                            >
                                Back to the dashboard
                            </Button>
                            <Button href={serverUrl} color="primary" variant="outlined">
                                MakeUofT home
                            </Button>
                        </>
                    }
                >
                    The link may be broken, or the page may have moved.
                </EmptyState>
            </div>
        </>
    );
};

export default NotFound;
