import React from "react";
import Modal from "@material-ui/core/Modal";
import Button from "@material-ui/core/Button";
import styles from "components/general/PopupModal/PopupModal.module.scss";
import Backdrop from "@material-ui/core/Backdrop";
import Slide from "@material-ui/core/Slide";

interface PopupModalProps {
    title?: string;
    description: string;
    isVisible: boolean;
    submitText?: string;
    cancelText?: string;
    /** Style the confirm button as a destructive (danger) action. */
    destructive?: boolean;
    submitHandler(): any;
    cancelHandler(): any;
}

const PopupModal = ({
    title,
    description,
    isVisible,
    submitText,
    cancelText,
    destructive = false,
    submitHandler,
    cancelHandler,
}: PopupModalProps) => (
    <Modal
        open={isVisible}
        className={styles.modal}
        closeAfterTransition
        BackdropComponent={Backdrop}
        BackdropProps={{ timeout: 500 }}
        onClose={cancelHandler}
        aria-labelledby={title ? "popup-modal-title" : undefined}
        aria-describedby="popup-modal-description"
    >
        <Slide in={isVisible} direction="up">
            <div className={styles.modalGrid} role="dialog" aria-modal="true">
                {title && (
                    <h2 className={styles.title} id="popup-modal-title">
                        {title}
                    </h2>
                )}
                <p className={styles.description} id="popup-modal-description">
                    {description}
                </p>
                <div className={styles.actions}>
                    <Button onClick={cancelHandler}>{cancelText ?? "Cancel"}</Button>
                    <Button
                        onClick={submitHandler}
                        color={destructive ? "secondary" : "primary"}
                        variant="contained"
                    >
                        {submitText ?? "Submit"}
                    </Button>
                </div>
            </div>
        </Slide>
    </Modal>
);

export default PopupModal;
