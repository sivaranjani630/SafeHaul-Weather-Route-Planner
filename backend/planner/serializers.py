from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers


class PlaceSerializer(serializers.Serializer):
    label = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class PlanRequestSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departure = serializers.DateTimeField()
    load_lb = serializers.IntegerField(min_value=0, max_value=100_000)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)
    wind_basis = serializers.ChoiceField(choices=["sustained", "gust"], default="sustained")

    def validate_interval_miles(self, value):
        return int(value)

    def validate(self, attrs):
        o, d = attrs["origin"], attrs["destination"]
        if abs(o["lat"] - d["lat"]) < 0.01 and abs(o["lon"] - d["lon"]) < 0.01:
            raise serializers.ValidationError("Origin and destination are the same place.")
        now = timezone.now()
        dep = attrs["departure"]
        if dep < now - timedelta(hours=24):
            raise serializers.ValidationError({"departure": "Departure can be at most 24 hours in the past."})
        if dep > now + timedelta(days=14):
            raise serializers.ValidationError({"departure": "Forecasts are only available up to 14 days ahead."})
        return attrs
