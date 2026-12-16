import React from "react";
import Typography from "@material-ui/core/Typography";
import Button from "@material-ui/core/Button";
import TextField from "@material-ui/core/TextField";
import LinearProgress from "@material-ui/core/LinearProgress";

import FileCopyIcon from "@material-ui/icons/FileCopyOutlined";
import ExitToAppIcon from "@material-ui/icons/ExitToApp";
import SideSheetRight from "components/general/SideSheetRight/SideSheetRight";
import { Formik, FormikValues } from "formik";

import styles from "./EditTeam.module.scss";
import { isTeamModalVisibleSelector, closeTeamModalItem } from "slices/ui/uiSlice";
import { useDispatch, useSelector } from "react-redux";
import { Grid } from "@material-ui/core";
import { maxTeamSize, minTeamSize } from "constants.js";
import {
    isJoinLoadingSelector,
    isLeaveTeamLoadingSelector,
    joinTeam,
    leaveTeam,
} from "slices/event/teamSlice";

interface TeamModalProps {
    teamCode: string;
    canChangeTeam: boolean;
    teamSize: number;
}

const TeamInfoBlock = ({ teamCode, teamSize }: TeamModalProps) => {
    const spotsLeft = maxTeamSize - teamSize;
    return (
        <div className={styles.teamCode}>
            <div>
                <span className={styles.teamCodeLabel}>Team code</span>
                <strong className={styles.teamCodeValue}>{teamCode}</strong>
            </div>
            <Button
                color="primary"
                variant="outlined"
                size="small"
                startIcon={<FileCopyIcon fontSize="small" />}
                onClick={() => navigator.clipboard.writeText(teamCode)}
            >
                Copy
            </Button>
            <p className={styles.teamCodeSpots}>
                There {spotsLeft === 1 ? "is 1 spot" : `are ${spotsLeft} spots`}{" "}
                remaining on your team.
            </p>
        </div>
    );
};

const TeamChangeForm = ({ canChangeTeam, teamCode }: TeamModalProps) => {
    const dispatch = useDispatch();
    const isJoinTeamLoading = useSelector(isJoinLoadingSelector);

    const handleSubmitExternal = (values: FormikValues) => {
        dispatch(joinTeam(values.teamCode));
    };

    return (
        <>
            <Typography variant="h3" className={styles.heading}>
                Join a different team
            </Typography>
            <Formik
                initialValues={{
                    teamCode: "",
                }}
                onSubmit={handleSubmitExternal}
            >
                {({ errors, handleSubmit, handleChange, values }) => (
                    <form
                        noValidate
                        onSubmit={handleSubmit}
                        autoComplete="off"
                        className={styles.teamForm}
                    >
                        <Grid container spacing={2} alignItems="center">
                            <Grid item xs={12} sm>
                                <TextField
                                    fullWidth={true}
                                    label="Team code"
                                    name="teamCode"
                                    variant="outlined"
                                    value={values.teamCode}
                                    onChange={handleChange}
                                />
                            </Grid>
                            <Grid item>
                                <Button
                                    color={"primary"}
                                    variant="contained"
                                    disabled={
                                        !canChangeTeam
                                            ? true
                                            : isJoinTeamLoading
                                            ? true
                                            : values.teamCode === ""
                                            ? true
                                            : values.teamCode === teamCode
                                    }
                                    type="submit"
                                >
                                    Join team
                                </Button>
                            </Grid>
                        </Grid>
                    </form>
                )}
            </Formik>
        </>
    );
};

export const EditTeam = ({ teamCode, canChangeTeam, teamSize }: TeamModalProps) => {
    const dispatch = useDispatch();
    const closeTeamModal = () => dispatch(closeTeamModalItem());
    const isTeamModalVisible: boolean = useSelector(isTeamModalVisibleSelector);
    const handleLeaveTeam = () => dispatch(leaveTeam());
    const isLeaveTeamLoading = useSelector(isLeaveTeamLoadingSelector);
    const isJoinTeamLoading = useSelector(isJoinLoadingSelector);

    return (
        <SideSheetRight
            title="Edit team"
            isVisible={isTeamModalVisible}
            handleClose={closeTeamModal}
        >
            <div className={styles.editTeamModal}>
                <div className={styles.editTeamModalDiv}>
                    <Typography variant="body1">
                        Teams need {minTeamSize} to {maxTeamSize} members to order
                        hardware. Share your code with others or join another team.
                    </Typography>
                    <Typography variant="body2" className={styles.note}>
                        You do not have to stay in the same team you applied with.
                    </Typography>
                    <TeamInfoBlock
                        teamCode={teamCode}
                        canChangeTeam={false}
                        teamSize={teamSize}
                    />
                    <Typography variant="body1" className={styles.lockNote}>
                        Your team will be locked after you make your first order. After
                        that, in order to leave the team or add new members, please
                        speak to the tech team at the tech station.
                    </Typography>

                    <TeamChangeForm
                        teamCode={teamCode}
                        canChangeTeam={canChangeTeam}
                        teamSize={teamSize}
                    />
                    {isJoinTeamLoading ||
                        (isLeaveTeamLoading && (
                            <LinearProgress style={{ marginTop: "10px" }} value={0} />
                        ))}
                </div>
                <div className={styles.formButton}>
                    <Button
                        variant="outlined"
                        color="secondary"
                        type="submit"
                        startIcon={<ExitToAppIcon />}
                        disabled={isJoinTeamLoading || isLeaveTeamLoading}
                        onClick={handleLeaveTeam}
                    >
                        Leave team
                    </Button>
                </div>
            </div>
        </SideSheetRight>
    );
};

export default EditTeam;
