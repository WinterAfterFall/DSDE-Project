import findspark
findspark.init()

from pyspark.sql import SparkSession
from pyspark.sql.functions import when, col, concat_ws, lit, coalesce
from pyspark.sql.types import DoubleType

def get_cleaned_longdo_data(file_path="longdo_events.csv"):
    spark = SparkSession.builder \
        .appName("LongdoEvents") \
        .config("spark.driver.host", "127.0.0.1") \
        .config("spark.driver.bindAddress", "127.0.0.1") \
        .config("spark.network.timeout", "600s") \
        .config("spark.executor.heartbeatInterval", "120s") \
        .getOrCreate()
        
    spark.sparkContext.setLogLevel("ERROR")

    try:
        df = spark.read.csv(file_path, header=True, inferSchema=True)
    except Exception as e:
        print(f"Error loading file: {e}")
        return None

    df = df.withColumn("Type", 
        when(col("icon_url").contains("trafficjam"), "รถติด")
        .when(col("icon_url").contains("roadclosed"), "ถนนปิด")
        .when(col("icon_url").contains("warning"), "ระวัง")
        .when(col("icon_url").contains("diversion"), "เบี่ยงจราจร")
        .when(col("icon_url").contains("accident"), "อุบัติเหตุ")
        .when(col("icon_url").contains("checkpoint"), "ด่านตรวจ")
        .when(col("icon_url").contains("information"), "ประกาศ")
        .when(col("icon_url").contains("carbreakdown"), "รถเสีย")
        .when(col("icon_url").contains("fire"), "ไฟไหม้")
        .when(col("icon_url").contains("flood"), "น้ำท่วม")
        .when(col("icon_url").contains("rain"), "ฝนตก")
        .when(col("icon_url").contains("complaint"), "ร้องเรียน")
        .when(col("icon_url").contains("construction"), "ก่อสร้าง")
        .when(col("icon_url").contains("event"), "การจัดงาน")
        .otherwise(None)
    )

    # รายการเขตตามลำดับ
    districts = [
        "พระนคร", "ดุสิต", "ป้อมปราบศัตรูพ่าย", "สัมพันธวงศ์", "บางรัก", "ยานนาวา", "สาทร", 
        "บางคอแหลม", "พญาไท", "ราชเทวี", "ธนบุรี", "คลองสาน", "พระโขนง", "คลองเตย", 
        "ประเวศ", "สวนหลวง", "บางเขน", "บางกะปิ", "ลาดพร้าว", "บึงกุ่ม", "บางพลัด", 
        "ภาษีเจริญ", "จอมทอง", "ราษฎร์บูรณะ", "บางนา", "ทุ่งครุ", "บางแค", "วังทองหลาง", 
        "คันนายาว", "สะพานสูง", "สายไหม", "หนองจอก", "มีนบุรี", "ลาดกระบัง", "ตลิ่งชัน", 
        "หนองแขม", "บางขุนเทียน", "บางซื่อ", "ดินแดง", "จตุจักร", "ดอนเมือง", "หลักสี่", 
        "บางบอน", "ทวีวัฒนา", "คลองสามวา"
    ]

    df = df.withColumn("combined_text", concat_ws(" ", col("Title"), col("description")))

    district_expr = None
    for district in districts:
        condition = col("combined_text").contains(district)
        if district_expr is None:
            district_expr = when(condition, lit(district))
        else:
            district_expr = district_expr.when(condition, lit(district))

    df = df.withColumn("district", district_expr.otherwise(None))
    df = df.drop("combined_text")

    # Dictionary ของพิกัดแต่ละเขต
    bangkok_districts_coords = {
        "พระนคร": {"lat": 13.7644, "long": 100.4992},
        "ดุสิต": {"lat": 13.7769, "long": 100.5207},
        "ป้อมปราบศัตรูพ่าย": {"lat": 13.7580, "long": 100.5131},
        "สัมพันธวงศ์": {"lat": 13.7314, "long": 100.5142},
        "บางรัก": {"lat": 13.7308, "long": 100.5242},
        "ยานนาวา": {"lat": 13.6969, "long": 100.5431},
        "สาทร": {"lat": 13.7251, "long": 100.5249},
        "บางคอแหลม": {"lat": 13.6933, "long": 100.5083},
        "พญาไท": {"lat": 13.7800, "long": 100.5428},
        "ราชเทวี": {"lat": 13.7576, "long": 100.5349},
        "ธนบุรี": {"lat": 13.7249, "long": 100.4867},
        "คลองสาน": {"lat": 13.7303, "long": 100.5026},
        "พระโขนง": {"lat": 13.7027, "long": 100.6014},
        "คลองเตย": {"lat": 13.7082, "long": 100.5846},
        "ประเวศ": {"lat": 13.7169, "long": 100.6946},
        "สวนหลวง": {"lat": 13.7302, "long": 100.6385},
        "บางเขน": {"lat": 13.8739, "long": 100.5963},
        "บางกะปิ": {"lat": 13.7658, "long": 100.6477},
        "ลาดพร้าว": {"lat": 13.8037, "long": 100.6036},
        "บึงกุ่ม": {"lat": 13.7853, "long": 100.6690},
        "บางพลัด": {"lat": 13.7932, "long": 100.5036},
        "ภาษีเจริญ": {"lat": 13.7147, "long": 100.4357},
        "จอมทอง": {"lat": 13.6772, "long": 100.4846},
        "ราษฎร์บูรณะ": {"lat": 13.6822, "long": 100.5056},
        "บางนา": {"lat": 13.6680, "long": 100.6044},
        "ทุ่งครุ": {"lat": 13.6472, "long": 100.4958},
        "บางแค": {"lat": 13.6960, "long": 100.4093},
        "วังทองหลาง": {"lat": 13.7844, "long": 100.6033},
        "คันนายาว": {"lat": 13.8271, "long": 100.6826},
        "สะพานสูง": {"lat": 13.7709, "long": 100.6865},
        "สายไหม": {"lat": 13.9137, "long": 100.6508},
        "หนองจอก": {"lat": 13.8557, "long": 100.8624},
        "มีนบุรี": {"lat": 13.8139, "long": 100.7480},
        "ลาดกระบัง": {"lat": 13.7243, "long": 100.7840},
        "ตลิ่งชัน": {"lat": 13.7766, "long": 100.4566},
        "หนองแขม": {"lat": 13.7049, "long": 100.3490},
        "บางขุนเทียน": {"lat": 13.6608, "long": 100.4359},
        "บางซื่อ": {"lat": 13.8099, "long": 100.5372},
        "ดินแดง": {"lat": 13.7699, "long": 100.5649},
        "จตุจักร": {"lat": 13.8286, "long": 100.5598},
        "ดอนเมือง": {"lat": 13.9131, "long": 100.5902},
        "หลักสี่": {"lat": 13.8876, "long": 100.5794},
        "บางบอน": {"lat": 13.6592, "long": 100.3991},
        "ทวีวัฒนา": {"lat": 13.7885, "long": 100.3343},
        "คลองสามวา": {"lat": 13.8598, "long": 100.7046},
    }

    lat_cast = col("lat").cast(DoubleType())
    long_cast = col("long").cast(DoubleType())

    lat_expr = lat_cast
    long_expr = long_cast

    for district, coords in bangkok_districts_coords.items():
        condition = (col("district") == district)
        lat_expr = when(condition & lat_cast.isNull(), lit(coords["lat"])).otherwise(lat_expr)
        long_expr = when(condition & long_cast.isNull(), lit(coords["long"])).otherwise(long_expr)

    df = df.withColumn("lat", lat_expr)
    df = df.withColumn("long", long_expr)

    df = df.filter(
        (col("lat").between(13, 14)) 
        & (col("long").between(100, 101))
    )
    df = df.filter(col("Type").isNotNull())
    df = df.filter(col("district").isNotNull())

    columns_to_drop = [
        "description", 
        "posted_by", 
        "icon_url", 
        "avatar_url", 
        "count_info", 
        "scraped_at"
    ]
    df = df.drop(*columns_to_drop)

    print(f"--- Longdo Data Cleaned: {df.count()} rows remaining ---")
    print("Remaining Columns:", df.columns)
    
    return df.toPandas()

    if __name__ == "__main__":
        result_df = get_cleaned_longdo_data()
        if result_df is not None:
            print(result_df.head())