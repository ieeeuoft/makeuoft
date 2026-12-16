import React, { useEffect, useState } from "react";
import styles from "./TeamDetail.module.scss";

import TeamInfoTable from "components/teamDetail/TeamInfoTable/TeamInfoTable";
import TeamActionTable from "components/teamDetail/TeamActionTable/TeamActionTable";

import { RouteComponentProps } from "react-router-dom";
import Header from "components/general/Header/Header";
import { Grid, TextField, IconButton } from "@material-ui/core";
import EditIcon from "@material-ui/icons/EditOutlined";
import SaveIcon from "@material-ui/icons/SaveOutlined";
import CloseIcon from "@material-ui/icons/Close";
import AccountBalanceWalletIcon from "@material-ui/icons/AccountBalanceWalletOutlined";
import DonutLargeIcon from "@material-ui/icons/DonutLargeOutlined";
import AccountBalanceIcon from "@material-ui/icons/AccountBalanceOutlined";
import PageTitle from "components/general/PageTitle/PageTitle";
import { AdminReturnedItemsTable } from "components/teamDetail/SimpleOrderTables/SimpleOrderTables";
import {
    errorSelector,
    getAdminTeamOrders,
    getCreditsUsedSelector,
    hardwareInOrdersSelector,
} from "slices/order/teamOrderSlice";

import { useDispatch, useSelector } from "react-redux";
import {
    getTeamInfoData,
    teamInfoErrorSelector,
    teamStartingCreditsSelector,
    updateParticipantIdErrorSelector,
    updateTeamCredits,
} from "slices/event/teamDetailSlice";
import AlertBox from "components/general/AlertBox/AlertBox";
import TeamCheckedOutOrderTable from "components/teamDetail/TeamCheckedOutOrderTable/TeamCheckedOutOrderTable";
import { getHardwareWithFilters, setFilters } from "slices/hardware/hardwareSlice";
import { getCategories } from "slices/hardware/categorySlice";
import ProductOverview from "components/inventory/ProductOverview/ProductOverview";
import TeamPendingOrderTable from "components/teamDetail/TeamPendingOrderTable/TeamPendingOrderTable";
import ProjectDescriptionDetail from "components/teamDetail/ProjectDescription/ProjectDescriptionDetail";

export interface PageParams {
    code: string;
}

const TeamDetail = ({ match }: RouteComponentProps<PageParams>) => {
    const dispatch = useDispatch();

    const hardwareIdsRequired = useSelector(hardwareInOrdersSelector);
    const teamCode = match.params.code.toUpperCase();
    const teamInfoError = useSelector(teamInfoErrorSelector);
    const orderError = useSelector(errorSelector);
    const creditsAvailable = useSelector(teamStartingCreditsSelector);
    const creditsUsed = useSelector(getCreditsUsedSelector);
    const creditsRemaining = creditsAvailable ? creditsAvailable - creditsUsed : 0;

    // Credits editing state
    const [isEditingCredits, setIsEditingCredits] = useState(false);
    const [editedCredits, setEditedCredits] = useState(creditsAvailable);

    // Update editedCredits when creditsAvailable changes
    useEffect(() => {
        setEditedCredits(creditsAvailable);
    }, [creditsAvailable]);

    const updateParticipantIdError = useSelector(updateParticipantIdErrorSelector);
    if (
        updateParticipantIdError === "Could not update participant id status: Error 404"
    ) {
        dispatch(getTeamInfoData(teamCode));
    }

    useEffect(() => {
        dispatch(getTeamInfoData(teamCode));
        dispatch(getCategories());
        dispatch(getAdminTeamOrders(teamCode));
    }, [dispatch, teamCode]);

    useEffect(() => {
        if (hardwareIdsRequired) {
            dispatch(setFilters({ hardware_ids: hardwareIdsRequired }));
            dispatch(getHardwareWithFilters());
        }
    }, [dispatch, hardwareIdsRequired]);

    const handleSaveCredits = () => {
        if (editedCredits >= 0) {
            dispatch(updateTeamCredits({ teamCode, credits: editedCredits }));
            setIsEditingCredits(false);
        }
    };

    const handleCancelEdit = () => {
        setEditedCredits(creditsAvailable);
        setIsEditingCredits(false);
    };

    return (
        <>
            <Header />
            <ProductOverview showAddToCartButton={false} />
            <div className={styles.teamDetail}>
                {teamInfoError ? (
                    <>
                        <PageTitle title={`Team ${teamCode}`} />
                        <AlertBox error={teamInfoError} />
                    </>
                ) : (
                    <>
                        <PageTitle title={`Team ${teamCode} overview`} />
                        <div className={styles.creditsSection}>
                            <div className={styles.stat}>
                                <AccountBalanceWalletIcon
                                    className={styles.statIcon}
                                    aria-hidden="true"
                                />
                                <div className={styles.statBody}>
                                    <span className={styles.statLabel}>
                                        Total credits
                                    </span>
                                    {isEditingCredits ? (
                                        <div className={styles.statEdit}>
                                            <TextField
                                                label="Total credits"
                                                type="number"
                                                value={editedCredits}
                                                onChange={(e) =>
                                                    setEditedCredits(
                                                        parseInt(e.target.value) || 0
                                                    )
                                                }
                                                size="small"
                                                variant="outlined"
                                                className={styles.statInput}
                                                inputProps={{ min: 0 }}
                                            />
                                            <IconButton
                                                color="primary"
                                                onClick={handleSaveCredits}
                                                size="small"
                                                title="Save"
                                                aria-label="Save credits"
                                            >
                                                <SaveIcon />
                                            </IconButton>
                                            <IconButton
                                                onClick={handleCancelEdit}
                                                size="small"
                                                title="Cancel"
                                                aria-label="Cancel editing credits"
                                            >
                                                <CloseIcon />
                                            </IconButton>
                                        </div>
                                    ) : (
                                        <span className={styles.statValue}>
                                            {creditsAvailable}
                                            <IconButton
                                                color="primary"
                                                onClick={() =>
                                                    setIsEditingCredits(true)
                                                }
                                                size="small"
                                                title="Edit Credits"
                                                aria-label="Edit total credits"
                                            >
                                                <EditIcon fontSize="small" />
                                            </IconButton>
                                        </span>
                                    )}
                                </div>
                            </div>
                            <div className={styles.stat}>
                                <DonutLargeIcon
                                    className={styles.statIcon}
                                    aria-hidden="true"
                                />
                                <div className={styles.statBody}>
                                    <span className={styles.statLabel}>Used</span>
                                    <span className={styles.statValue}>
                                        {creditsUsed}
                                    </span>
                                </div>
                            </div>
                            <div
                                className={`${styles.stat} ${
                                    creditsRemaining < 0 ? styles.statNegative : ""
                                }`}
                            >
                                <AccountBalanceIcon
                                    className={styles.statIcon}
                                    aria-hidden="true"
                                />
                                <div className={styles.statBody}>
                                    <span className={styles.statLabel}>Remaining</span>
                                    <span className={styles.statValue}>
                                        {creditsRemaining}
                                    </span>
                                </div>
                            </div>
                        </div>
                        <Grid container spacing={3} className={styles.teamDetailTables}>
                            <TeamInfoTable />
                            <TeamActionTable />
                        </Grid>
                        {orderError ? (
                            <AlertBox error={orderError} />
                        ) : (
                            <>
                                {/*<SimplePendingOrderFulfillmentTable />*/}
                                <ProjectDescriptionDetail />
                                <TeamPendingOrderTable />
                                <TeamCheckedOutOrderTable />
                                <AdminReturnedItemsTable />
                            </>
                        )}
                    </>
                )}
            </div>
        </>
    );
};

export default TeamDetail;
