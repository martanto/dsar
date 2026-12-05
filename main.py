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


if __name__ == "__main__":
    main()
