from dsar import DSAR


def main():
    dsar = DSAR(
        station="OJN",
        channel="EHZ",
        location="00",
        network="VG",
        start_date="2025-01-01",
        end_date="2025-01-31",
        sds_dir=r"D:\Data\OJN",
        overwrite=False,
        n_jobs=4,
        verbose=True,
    )

    dsar.run()

    dsar.plot(
        title="DSAR for OJN station",
        width=12,
        height=3,
        median_hour="24h",
        median_hour_color="red",
        median_day="3d",
        median_day_color="blue",
        x_days_interval=2,
        x_label_fontsize=6,
        x_label_rotation=-15,
        y_min=1,
        y_max=2,
        y_label_fontsize=6,
        marker_symbol="o",
        marker_size=2,
        marker_color="black",
        marker_alpha=0.1,
        legend_n_cols=4,
        legend_fontsize=6,
        eruption_dates=["2025-01-04", "2025-01-11"],
        file_type="png",
    )


if __name__ == "__main__":
    main()
