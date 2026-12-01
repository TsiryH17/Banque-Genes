from rest_framework.pagination import PageNumberPagination


class Pagination(PageNumberPagination):
    """Pagination par défaut, avec une taille de page ajustable par l'appelant.

    Les écrans qui remplissent une liste déroulante demandent plus de lignes
    d'un coup ; les tableaux gardent la taille par défaut.
    """
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 500
