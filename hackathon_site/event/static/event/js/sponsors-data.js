// Sponsors data configuration: the single list the landing page's sponsor board
// (sponsors-board.js) reads. Order = left to right along the breadboard; each sponsor
// becomes a DIP chip that links to its website (opens in a new tab). Two empty
// "open socket" chips that point to the sponsorship email are always added at the end.
//
// Fields:
//   name     (required) Company name, used for the link label and as a fallback if
//            the logo is missing or fails to load.
//   logo     Path relative to the static files directory (the static URL prefix is
//            set from the template), or an absolute URL. Use a tightly cropped,
//            transparent PNG or SVG: the logo is fitted to the chip face.
//   website  Where the chip links to.
// Optional:
//   pins     Pins per side of the chip (default 16, i.e. a DIP-32; allowed 4-30).
//            Bigger chips are longer, so the board (and the scroll) gets longer.
//   etch     How the logo is printed on the black chip:
//              (omitted)     etched in light grey; light/white areas of the logo are
//                            left unprinted (works for dark, coloured or
//                            white-background logos)
//              "silhouette"  the logo's whole shape etched in grey (use for
//                            white/light logos on a transparent background)
//              false         printed in the logo's own colours
window.SPONSORS_DATA = [
    {
        name: "Qualcomm",
        logo: "event/images/sponsors/qualcomm.png",
        website: "https://www.qualcomm.com",
    },
    // {
    //     name: "Alphawave Semi",
    //     logo: "event/images/sponsors/alphawave.png",
    //     website: "https://awavesemi.com",
    // },
    {
        name: "QNX",
        logo: "event/images/sponsors/qnx.png",
        website: "https://www.qnx.com",
    },
    {
        name: "Marvell",
        logo: "event/images/sponsors/marvell.png",
        website: "https://www.marvell.com",
    },
    {
        name: "AMD",
        logo: "event/images/sponsors/amd.png",
        website: "https://www.amd.com",
    },
    {
        name: "Microchip",
        logo: "event/images/sponsors/microchip.png",
        website: "https://www.microchip.com",
    },
    {
        name: "Hitachi",
        logo: "event/images/sponsors/hitachi.png",
        website: "https://www.hitachi.com",
    },
    {
        name: "MLH",
        logo: "event/images/sponsors/mlh.png",
        website: "https://mlh.io",
    },
    // {
    //     name: "Titan Haptics",
    //     logo: "event/images/sponsors/titan.png",
    //     website: "https://titanhaptics.com",
    // },

    /***
    {
        name: "Ubisoft",
        logo: "event/images/sponsors/ubisoft.png",
        website: "https://www.ubisoft.com"
    },
    {
        name: "AMD",
        logo: "event/images/sponsors/amd.png",
        website: "https://www.amd.com"
    },
    {
        name: "Indomie",
        logo: "event/images/sponsors/indomie.png",
        website: "https://www.indomie.com"
    },
    {
        name: "Microchip",
        logo: "event/images/sponsors/microchip.png",
        website: "https://www.microchip.com"
    },
    ***/
    // {
    //     name: "Altera",
    //     logo: "event/images/sponsors/altera.png",
    //     website: "https://www.altera.com",
    // },
    // {
    //     name: "University of Toronto ECE Department",
    //     logo: "event/images/sponsors/ece.png",
    //     website: "https://www.ece.utoronto.ca",
    // },
    // {
    //     name: "Edge Impulse",
    //     logo: "event/images/sponsors/edge_impulse.png",
    //     website: "https://www.edgeimpulse.com",
    // },
    // Add more sponsors here:
    // {
    //     name: "Company Name",
    //     logo: "event/images/sponsors/company-logo.png",
    //     website: "https://www.company.com"
    // },
];
