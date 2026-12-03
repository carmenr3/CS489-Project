import json
from datetime import date, timedelta

"""
Query 1
"""
def get_portland_two_night_stays(db, check_in: date):
    nights = [
        (check_in + timedelta(days=i)).isoformat() + "T00:00:00.000"
        for i in range(2)
    ]

    fields = [
        "listing_id", "name", "neighbourhood", "room_type",
        "accommodates", "property_type", "amenities",
        "price", "review_scores_rating"
    ]

    pipeline = [
        {
            "$match": {
                "city": "portland",
                "date": {"$in": nights},
                "available": True,
                "minimum_nights": {"$lte": 2},
                "maximum_nights": {"$gte": 2}
            }
        },
        {
            "$group": {
                "_id": {"city": "$city", "listing_id": "$listing_id"},
                "dates": {"$addToSet": "$date"}
            }
        },
        {
            "$match": {"dates": {"$size": 2}}
        },
        {
            "$lookup": {
                "from": "listings",
                "let": {
                    "id": "$_id.listing_id",
                    "city": "$_id.city"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$listing_id", "$$id"]},
                                    {"$eq": ["$city", "$$city"]}
                                ]
                            }
                        }
                    }
                ],
                "as": "listing"
            }
        },
        {
            "$unwind": "$listing"
        },
        {
            "$project": {
                "_id": 0,
                **{field: f"$listing.{field}" for field in fields}
            }
        },
        {
            "$sort": {
                "review_scores_rating": -1,
                "listing_id": 1
            }
        }
    ]

    return list(db.calendar.aggregate(pipeline))


"""
Query 2
"""
def get_neighbourhoods_without_availability(db, year, month):
    start = f"{year:04d}-{month:02d}-01T00:00:00.000"

    if month == 12:
        end = f"{year + 1:04d}-01-01T00:00:00.000"
    else:
        end = f"{year:04d}-{month + 1:02d}-01T00:00:00.000"

    pipeline = [
        {
            "$lookup": {
                "from": "listings",
                "let": {
                    "cityName": "$city",
                    "area": "$neighbourhood"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$city", "$$cityName"]},
                                    {"$eq": ["$neighbourhood", "$$area"]}
                                ]
                            }
                        }
                    },
                    {
                        "$lookup": {
                            "from": "calendar",
                            "let": {
                                "listingId": "$listing_id",
                                "listingCity": "$city"
                            },
                            "pipeline": [
                                {
                                    "$match": {
                                        "available": True,
                                        "date": {
                                            "$gte": start,
                                            "$lt": end
                                        },
                                        "$expr": {
                                            "$and": [
                                                {"$eq": ["$listing_id", "$$listingId"]},
                                                {"$eq": ["$city", "$$listingCity"]}
                                            ]
                                        }
                                    }
                                },
                                {"$limit": 1}
                            ],
                            "as": "listingAvail"
                        }
                    },
                    {
                        "$match": {
                            "listingAvail.0": {"$exists": True}
                        }
                    },
                    {"$limit": 1}
                ],
                "as": "listingExist"
            }
        },
        {
            "$match": {
                "listingExist.0": {"$exists": False}
            }
        },
        {
            "$project": {
                "_id": 0,
                "city": 1,
                "neighbourhood": 1
            }
        },
        {
            "$sort": {
                "city": 1,
                "neighbourhood": 1
            }
        }
    ]

    return list(db.neighbourhoods.aggregate(pipeline))


"""
Query 5
"""
def get_december_reviews_by_city(db):

    pipeline = [
        {
            "$match": {
                "month": 12
            }
        },
        {
            "$group": {
                "_id": {
                    "city": "$city",
                    "year": {
                        "$toInt": {
                            "$substrBytes": ["$date", 0, 4]
                        }
                    }
                },
                "total_reviews": {"$sum": 1}
            }
        },
        {
            "$project": {
                "_id": 0,
                "city": "$_id.city",
                "year": "$_id.year",
                "total_reviews": 1
            }
        },
        {
            "$sort": {
                "city": 1,
                "year": 1
            }
        }
    ]

    return list(db.reviews.aggregate(pipeline))


"""
Query 6
"""
def get_repeat_reviewer_recommendations(db):

    pipeline = [
        {
            "$group": {
                "_id": {
                    "reviewer_id": "$reviewer_id",
                    "reviewer_name": "$reviewer_name",
                    "listing_id": "$listing_id",
                    "city": "$city"
                },
                "review_months": {"$addToSet": "$month"},
                "num_reviews": {"$sum": 1}
            }
        },
        {
            "$match": {
                "num_reviews": {"$gt": 1}
            }
        },
        {
            "$unwind": "$review_months"
        },
        {
            "$lookup": {
                "from": "listings",
                "let": {
                    "reviewId": "$_id.listing_id",
                    "reviewCity": "$_id.city"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$listing_id", "$$reviewId"]},
                                    {"$eq": ["$$reviewCity", "$city"]}
                                ]
                            }
                        }
                    }
                ],
                "as": "reviewListings"
            }
        },
        {
            "$unwind": "$reviewListings"
        },
        {
            "$lookup": {
                "from": "listings",
                "let": {
                    "hostId": "$reviewListings.host_id",
                    "reviewCity": "$_id.city"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$host_id", "$$hostId"]},
                                    {"$eq": ["$city", "$$reviewCity"]}
                                ]
                            }
                        }
                    }
                ],
                "as": "hostListings"
            }
        },
        {
            "$unwind": "$hostListings"
        },
        {
            "$lookup": {
                "from": "calendar",
                "let": {
                    "listingId": "$hostListings.listing_id",
                    "listingCity": "$hostListings.city",
                    "reviewMonth": "$review_months"
                },
                "pipeline": [
                    {
                        "$match": {
                            "available": True,
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$listing_id", "$$listingId"]},
                                    {"$eq": ["$city", "$$listingCity"]},
                                    {"$eq": ["$month", "$$reviewMonth"]}
                                ]
                            }
                        }
                    },
                    {"$limit": 1}
                ],
                "as": "availableListings"
            }
        },
        {
            "$match": {
                "availableListings.0": {"$exists": True}
            }
        },
        {
            "$addFields": {
                "previously_booked": {
                    "$eq": [
                        "$hostListings.listing_id",
                        "$_id.listing_id"
                    ]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "listing_name": "$hostListings.name",
                "listing_url": "$hostListings.listing_url",
                "description": "$hostListings.description",
                "host_name": "$hostListings.host_name",
                "reviewer_name": "$_id.reviewer_name",
                "previously_booked": 1,
                "minimum_nights": {
                    "$arrayElemAt": [
                        "$availableListings.minimum_nights", 0
                    ]
                },
                "maximum_nights": {
                    "$arrayElemAt": [
                        "$availableListings.maximum_nights", 0
                    ]
                }
            }
        }
    ]

    return list(db.reviews.aggregate(pipeline, allowDiskUse=True))
